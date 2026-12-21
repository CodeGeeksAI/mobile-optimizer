import { useLayoutEffect, useRef, useState } from "react";
import type { FileProposal, Proposal } from "./assistantBridge";
import type { Criteria, useFileFilters } from "./fileFilters";
import type { ScanEvent } from "./useFileScan";
import type { FileSelection, useSelection } from "./useSelection";
import type { View } from "./App";

interface Context {
  criteria?: Criteria;
  count: number;
  busy: boolean;
  canUndo: boolean;
}
type FileProgress = "scanning" | "filtering" | "largest" | "largestVideos" | "latest" | "selecting";
interface Request { question?: string; proposal: FileProposal }

// The owner can keep editing while the provider answers. Snapshot identity
// changes on edits, navigation, a new scan or leaving this phone's workspace.
export function useGoals(view: View, show: (view: View) => void) {
  const snapshot = useRef<Context>({ count: 0, busy: false, canUndo: false });
  const [request, dispatch] = useState<Request>();
  const [progress, setProgress] = useState<FileProgress>();
  useLayoutEffect(() => () => { snapshot.current = { ...snapshot.current }; }, [view]);

  function accept(start: Context, question: string, proposal: Proposal) {
    if (start !== snapshot.current || start.busy) throw "stale";
    if (proposal.action === "navigate") {
      if (!["overview", "storage", "files"].includes(proposal.view)) throw "clarify";
      show(proposal.view);
      return;
    }
    if (proposal.action === "explain") throw "credentials";
    if (proposal.action === "undo") {
      if (!start.canUndo) throw "nothing";
    } else if (proposal.action === "prepare") {
      if (proposal.delete_category !== undefined && (proposal.delete_category !== "screenshot" ||
          proposal.operation === "delete" || proposal.target_bytes !== undefined ||
          proposal.criteria?.category !== "image")) throw "clarify";
      if (proposal.target_bytes !== undefined &&
          (!Number.isSafeInteger(proposal.target_bytes) || proposal.target_bytes < 1 || proposal.operation === "delete")) throw "clarify";
      if (!["copy", "move", "delete"].includes(proposal.operation) || (!proposal.criteria && !start.count)) throw "clarify";
    } else if (!["show", "select", "narrow"].includes(proposal.action) || !proposal.criteria) {
      throw "clarify";
    }
    dispatch({ question, proposal });
    show("files");
  }

  function browse(criteria: Criteria) {
    if (snapshot.current.busy) return;
    dispatch({ proposal: { action: "show", criteria } });
    show("files");
  }

  return { snapshot, request, accept, browse, progress: view === "files" ? progress : undefined, setProgress, consume: () => dispatch(undefined) };
}

export type Goals = ReturnType<typeof useGoals>;
type Filters = ReturnType<typeof useFileFilters>;
type Selection = ReturnType<typeof useSelection>;
type ScanStatus = Extract<ScanEvent, { event: "batch" }>["data"]["status"];
type Suggestion = Extract<FileProposal, { action: "prepare" }>;
interface Snapshot {
  criteria?: Criteria;
  draft: Filters["draft"];
  selection?: FileSelection;
  question?: string;
  suggestion?: Suggestion;
}

interface Waiting {
  before: Snapshot;
  draft: Filters["draft"];
  proposal: Exclude<FileProposal, { action: "undo" }>;
}

export function useFileGoals(goals: Goals | undefined, filters: Filters, selection: Selection,
  status: ScanStatus, busy: boolean, active: boolean) {
  const { draft, applied, matching } = filters;
  const current = selection.selection;
  const [description, describe] = useState<{ text?: string; criteria?: Criteria }>();
  const question = description?.criteria === applied ? description?.text : undefined;
  const [suggestion, suggest] = useState<Suggestion>();
  const [waiting, wait] = useState<Waiting>();
  const [undoPoint, remember] = useState<{ before: Snapshot; after: FileSelection | undefined; draft: Filters["draft"] }>();
  const [revision, resetReview] = useState(0);
  const canUndo = Boolean(undoPoint && undoPoint.after === current && undoPoint.draft === draft);
  // Keep the command field busy after interpretation, through the actual file work.
  const setProgress = goals?.setProgress;
  useLayoutEffect(() => {
    if (!active || !setProgress) return;
    if (applied && status === "scanning") setProgress("scanning");
    else if (filters.pending && applied?.largest) setProgress(applied.category === "video" ? "largestVideos" : "largest");
    else if (filters.pending && applied?.latest) setProgress("latest");
    else if (filters.pending) setProgress("filtering");
    else if (selection.busy) setProgress("selecting");
    else setProgress(undefined);
    return () => setProgress(undefined);
  }, [active, applied, status, filters.pending, selection.busy, setProgress]);

  const ref = goals?.snapshot;
  useLayoutEffect(() => {
    if (!ref) return;
    ref.current = { criteria: applied, count: current?.count ?? 0, busy: busy || !!waiting,
      canUndo: canUndo || !!current?.previous };
    return () => { ref.current = { count: 0, busy: false, canUndo: false }; };
  }, [ref, applied, draft, current, busy, waiting, canUndo]);

  function undo() {
    if (busy) return;
    if (!canUndo || !undoPoint) {
      void selection.edit({ action: "undo" });
      return;
    }
    const { before } = undoPoint;
    selection.restore(before.selection);
    filters.show(before.criteria);
    filters.setDraft(before.draft);
    describe({ text: before.question, criteria: before.criteria });
    suggest(before.suggestion);
    remember(undefined);
    if (before.suggestion !== suggestion) resetReview(n => n + 1);
  }

  const request = goals?.request;
  useLayoutEffect(() => {
    if (!request) return;
    goals?.consume();
    if (busy || !active) return;
    const { proposal } = request;
    if (proposal.action === "undo") return undo();
    const before = { criteria: applied, draft, selection: current, question, suggestion };
    const nextDraft = proposal.criteria ? filters.show(proposal.criteria) ?? draft : draft;
    describe({ text: request.question, criteria: proposal.criteria ?? applied });
    remember(undefined);
    // Narrowing changes the selection, which already invalidates the plan.
    // Preserve the owner's current operation and destination in the review.
    if (proposal.action !== "narrow") {
      resetReview(n => n + 1);
      suggest(undefined);
    }
    if (proposal.action === "show" || !proposal.criteria) {
      if (proposal.action === "prepare") {
        const keepGoal = proposal.operation !== "delete" && !proposal.criteria && suggestion?.target_bytes;
        suggest(keepGoal && !proposal.target_bytes ? { ...proposal, target_bytes: keepGoal } : proposal);
      }
      remember({ before, after: current, draft: nextDraft });
    } else {
      wait({ proposal, before, draft: nextDraft });
    }
  }, [request]);

  useLayoutEffect(() => {
    if (!waiting) return;
    const { before, proposal } = waiting;
    if (!active || busy || draft !== waiting.draft || applied !== proposal.criteria ||
        current !== before.selection || filters.failed || status === "failed" || status === "cancelled") {
      wait(undefined);
      return;
    }
    // Never mark an early batch or add files arriving after the snapshot.
    if (status === "scanning" || filters.pending) return;
    wait(undefined);
    // A space target cannot add candidates to a hand-picked selection.
    const goal = proposal.action === "prepare" && proposal.target_bytes;
    const restricted = goal && current && (current.count > 0 || current.scope || current.excluded.length);
    const action = proposal.action === "narrow" || restricted ? "narrow" : "select-matching";
    void selection.edit({ action, files: matching, scan_status: status }).then(after => {
      if (!after) return;
      remember({ before, after, draft });
      if (proposal.action === "prepare") suggest(after.count || goal ? proposal : undefined);
      else if (proposal.action !== "narrow") suggest(undefined);
    });
  }, [waiting, active, busy, draft, applied, current, status, filters.failed, filters.pending, matching]);

  return { question, suggestion, canUndo, undo, waiting: !!waiting, revision };
}
