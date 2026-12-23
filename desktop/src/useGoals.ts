import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type { FileProposal, Proposal } from "./assistantBridge";
import type { Criteria, useFileFilters } from "./fileFilters";
import type { Scan, useFileScan } from "./useFileScan";
import type { FileMeasurement } from "./fileTotals";
import type { FileSelection, useSelection } from "./useSelection";
import { review, type Transfer, type ProgressState } from "./transferBridge";
import type { View } from "./App";

interface Context {
  criteria?: Criteria;
  count: number;
  visibleCount?: number;
  sameSet?: boolean;
  fileGoal?: boolean;
  visible?: FileMeasurement;
  marked?: FileMeasurement;
  busy: boolean;
  canUndo: boolean;
}
type FileProgress = ProgressState | "scanning" | "filtering" | "largest" | "largestVideos" | "latest" | "selecting" | "preparing";
export class ScanFailure {
  constructor(readonly cause: Scan["error"]) {}
}

interface Request {
  question?: string;
  proposal: FileProposal | { action: "edit"; criteria: Partial<Criteria> };
  revisit?: FileMeasurement["view"];
  rescan?: boolean;
  done?: (error?: string | ScanFailure, measurement?: FileMeasurement) => void;
}

// The owner can keep editing while the provider answers. Snapshot identity
// changes on edits, a new scan or leaving this phone's workspace. Switching
// tabs keeps the same results, manual marks and exclusions.
export function useGoals(show: (view: View) => void, filesOpened: boolean) {
  const snapshot = useRef<Context>({ count: 0, busy: false, canUndo: false });
  const [request, dispatch] = useState<Request>();
  // An archive draft reserves the file editor, but only a running operation
  // should prevent an independent analysis from Overview.
  const [changingFiles, setChangingFiles] = useState(false);
  const [conversationRevision, setConversationRevision] = useState(0);
  const [fileRevision, setFileRevision] = useState(0);
  const [previousResults, setPreviousResults] = useState(false);
  const editedFiles = useCallback(() => {
    setPreviousResults(false);
    setFileRevision(previous => previous + 1);
  }, []);
  const [replacement, setReplacement] = useState<"ask" | "replace">();
  const [partial, setPartial] = useState<{ measurement: FileMeasurement; review: () => void; rescan: () => void }>();
  const [progress, setProgress] = useState<FileProgress>();

  function accept(start: Context, question: string, proposal: Proposal, revisit?: FileMeasurement["view"], rescan = false) {
    if (revisit && proposal.action !== "show") throw "unrecoverable";
    if (start !== snapshot.current || start.busy) throw "stale";
    if (proposal.action === "measure") {
      const result = proposal.scope === "visible" ? start.visible : proposal.scope === "marked" ? start.marked : undefined;
      if (!result) throw "clarify";
      return result;
    }
    if (proposal.action === "navigate") {
      if (!["overview", "storage", "files"].includes(proposal.view)) throw "clarify";
      show(proposal.view);
      return;
    }
    if (proposal.action === "explain") throw "credentials";
    if (proposal.action === "undo") {
      if (!start.canUndo) throw "nothing";
    } else if (proposal.action === "prepare") {
      if (proposal.destination_alias !== undefined && (proposal.operation === "delete" ||
          typeof proposal.destination_alias !== "string" || !proposal.destination_alias.trim())) throw "clarify";
      if (proposal.destination_kind !== undefined && (!proposal.destination_alias ||
          !["network", "computer"].includes(proposal.destination_kind))) throw "clarify";
      if (proposal.scope === "visible" && (!start.visibleCount || !proposal.criteria)) throw "clarify";
      if (proposal.scope === "marked" && (!start.count || proposal.criteria)) throw "clarify";
      if (proposal.delete_category !== undefined && (proposal.delete_category !== "screenshot" ||
          proposal.operation === "delete" || proposal.target_bytes !== undefined ||
          !["image", "photo-or-screenshot"].includes(proposal.criteria?.category ?? ""))) throw "clarify";
      if (proposal.target_bytes !== undefined &&
          (!Number.isSafeInteger(proposal.target_bytes) || proposal.target_bytes < 1 || proposal.operation === "delete")) throw "clarify";
      if (!["copy", "move", "delete"].includes(proposal.operation) || (!proposal.criteria && !start.count)) throw "clarify";
    } else if (!["show", "select", "add", "narrow", "total"].includes(proposal.action) || !proposal.criteria) {
      throw "clarify";
    }
    return new Promise<FileMeasurement | undefined>((resolve, reject) => {
      dispatch({ question, proposal, revisit, rescan: rescan && filesOpened,
        done: (error, measurement) => error ? reject(error) : resolve(measurement) });
    });
  }

  function browse(criteria: Criteria) {
    if (snapshot.current.busy) return;
    dispatch({ proposal: { action: "show", criteria } });
  }

  function editFilters(criteria: Partial<Criteria>) {
    if (!snapshot.current.busy && !request) dispatch({ proposal: { action: "edit", criteria } });
  }

  function retryScan() {
    if (!request) return;
    setPartial(undefined);
    setProgress("scanning");
    dispatch({ ...request, rescan: true });
  }

  function requestUndo() {
    if (!snapshot.current.busy && !request) dispatch({ proposal: { action: "undo" } });
  }

  function finish(error?: string | ScanFailure, measurement?: FileMeasurement) {
    if (!request) return;
    dispatch(undefined);
    setPartial(undefined);
    setProgress(undefined);
    setReplacement(undefined);
    if (!error && request.proposal.action !== "total") setPreviousResults(false);
    if (request.proposal.action !== "total" && (!error || error === "stale")) show("files");
    request.done?.(error, measurement);
  }

  function revise() {
    snapshot.current = { ...snapshot.current };
    finish("stale");
  }

  function changeConversation() {
    finish("stopped");
    setConversationRevision(value => value + 1);
  }

  return { changingFiles, setChangingFiles, snapshot, request, accept, browse, editFilters, partial, setPartial, retryScan, requestUndo, progress, setProgress, finish, revise, replacement, setReplacement,
    previousResults, setPreviousResults, conversationRevision, changeConversation, fileRevision, editedFiles, preview: !!request && !filesOpened, stop: () => finish("stopped") };
}

export type Goals = ReturnType<typeof useGoals>;
type Filters = ReturnType<typeof useFileFilters>;
type Selection = ReturnType<typeof useSelection>;
type Suggestion = Extract<FileProposal, { action: "prepare" }>;
type PlanStage = "choosing" | "draft" | "review";
export type PlanListener = (stage?: PlanStage) => void;

export function usePlanStage(listener?: PlanListener, stage?: PlanStage) {
  useLayoutEffect(() => {
    if (!stage || !listener) return;
    listener(stage);
    return () => listener(undefined);
  }, [listener, stage]);
}

interface Snapshot {
  criteria?: Criteria;
  result?: Filters["result"];
  within?: Filters["within"];
  draft: Filters["draft"];
  selection?: FileSelection;
  question?: string;
  suggestion?: Suggestion;
}

export function useFileGoals(goals: Goals | undefined, filters: Filters, selection: Selection,
  scanner: ReturnType<typeof useFileScan>, busy: boolean, active: boolean, refresh: () => void) {
  const { scan } = scanner;
  const { status, gaps, gap_reasons } = scan;
  const { draft, applied } = filters;
  const current = selection.selection;
  const [description, describe] = useState<{ text?: string; criteria?: Criteria }>();
  const question = description?.criteria === applied ? description?.text : undefined;
  const [suggestion, suggest] = useState<Suggestion>();
  const [plan, setStage] = useState<PlanStage>();
  // Hand a prepared preview to the newly mounted controls once. Undo and
  // reopening an edited draft must never resurrect that plan.
  const [initialReview, setInitialReview] = useState<Transfer | null>();
  const setPlan = useCallback((stage?: PlanStage) => {
    if (stage) setInitialReview(undefined);
    setStage(stage);
  }, []);
  const [undoPoint, remember] = useState<{ before: Snapshot; after: FileSelection | undefined; draft: Filters["draft"] }>();
  const [revision, resetReview] = useState(0);
  const canUndo = Boolean(undoPoint && undoPoint.after === current && undoPoint.draft === draft);
  const ref = goals?.preview ? undefined : goals?.snapshot;
  const fileGoal = active && !!suggestion?.target_bytes;
  useLayoutEffect(() => {
    if (!ref) return;
    const ready = !filters.pending && !filters.failed && (status === "complete" || status === "partial");
    const visible = ready ? filters.matching : [];
    // File IDs are path-based. A rescan can find a changed file at the same path.
    const marks = new Map(current?.files.map(file => [file.id, file]));
    const sameSet = !!marks.size && marks.size === visible.length && visible.every(file => {
      const match = marks.get(file.id);
      return match?.path === file.path && match.size === file.size && match.modified === file.modified;
    });
    ref.current = { criteria: applied, count: marks.size, busy, fileGoal, visibleCount: visible.length, sameSet,
      visible: ready ? { scope: "visible", count: filters.matching.length, status, gaps, gap_reasons,
        bytes: filters.result?.bytes ?? scan.bytes, extensions: applied?.extensions, uncertain: filters.uncertain.length } : undefined,
      marked: current ? { scope: "marked", count: current.count, bytes: current.bytes, gaps, gap_reasons,
        status: current.scope?.status ?? status } : undefined,
      canUndo: canUndo || !!current?.previous };
    return () => { ref.current = { count: 0, busy: false, canUndo: false }; };
  }, [ref, applied, draft, current, busy, fileGoal, canUndo, plan, status, filters.matching, filters.pending, filters.failed]);

  function undo() {
    if (busy) return;
    if (!canUndo || !undoPoint) {
      void selection.edit({ action: "undo" });
      return;
    }
    goals?.editedFiles();
    const { before } = undoPoint;
    selection.restore(before.selection);
    filters.show(before.criteria, before.result, before.within);
    filters.setDraft(before.draft);
    describe({ text: before.question, criteria: before.criteria });
    suggest(before.suggestion);
    remember(undefined);
    resetReview(n => n + 1);
  }

  const request = goals?.request;
  const baseline = useRef<{ request: Request; before: Snapshot } | undefined>(undefined);
  useLayoutEffect(() => {
    if (!request || !goals) return;
    if (baseline.current?.request !== request) {
      baseline.current = { request, before: { criteria: applied, draft, selection: current,
        result: filters.result, within: filters.within, question, suggestion } };
    }
    const { before } = baseline.current;
    const { proposal } = request;
    const total = proposal.action === "total";
    if ((!active && !total) || busy || draft !== before.draft || applied !== before.criteria || current !== before.selection) {
      return goals.finish("stale");
    }
    // Refining a draft keeps its destination. Once a review exists, even
    // narrowing the selection would invalidate the exact plan.
    const refining = proposal.action === "narrow" ||
      (proposal.action === "prepare" && proposal.target_bytes && suggestion?.target_bytes) ||
      (proposal.action === "undo" && canUndo && suggestion && undoPoint?.before.suggestion === suggestion);
    // A copy without a chosen destination or any manual edits is still just a selection.
    const newCopy = plan === "choosing" && canUndo && proposal.action === "prepare" &&
      proposal.operation === "copy" && ((proposal.criteria && !proposal.scope) || proposal.scope === "marked");
    if (!total && plan && !newCopy && (!refining || plan === "review") && goals.replacement !== "replace") {
      return goals.setReplacement("ask");
    }
    if (proposal.action === "edit") {
      // Opening the editor does not apply filters, mark a file or prepare a plan.
      filters.edit(proposal.criteria);
      return goals.finish();
    }
    if (proposal.action === "undo" && canUndo) {
      undo();
      return goals.finish();
    }
    const criteria = proposal.action === "undo" ? undefined : proposal.criteria;
    const named = proposal.action === "prepare" && proposal.destination_alias;
    if ((criteria || named) && status === "scanning") return goals.setProgress("scanning");

    // Stage both native responses before publishing anything. An edit, a
    // different request or a phone switch invalidates both together.
    let stale = false;
    const prepare = async (snapshot: Scan) => {
      if (stale) return;
      const { status, gaps, gap_reasons } = snapshot;
      if (proposal.action !== "undo" && (status === "failed" || status === "cancelled")) {
        return goals.finish(status === "cancelled" ? "scanCancelled" : new ScanFailure(snapshot.error));
      }
      if (proposal.action === "undo") {
        goals.setProgress("selecting");
        const restored = await selection.prepare({ action: "undo" });
        if (stale) return;
        selection.restore(restored);
        return goals.finish();
      }
      if (criteria?.largest) goals.setProgress(criteria.category === "video" ? "largestVideos" : "largest");
      else if (criteria?.latest) goals.setProgress("latest");
      else goals.setProgress(criteria ? "filtering" : "preparing");
      const frozen = "within_results" in proposal && proposal.within_results;
      if (frozen && (!applied || filters.pending || filters.failed)) return goals.finish("clarify");
      const visible = proposal.action === "prepare" && proposal.scope === "visible";
      if (visible && (filters.pending || filters.failed || !filters.matching.length)) return goals.finish("stale");
      let scope = frozen || visible ? filters.matching : undefined;
      if (request.revisit) {
        // Resolve IDs only against this scan. Never let a new match fill a
        // missing rank, even if a replacement has the same path or size.
        const refs = new Map(request.revisit.files.map(file => [file.id, file]));
        scope = snapshot.files.filter(file => {
          const ref = refs.get(file.id);
          return ref?.modified === file.modified && ref.size === file.size;
        });
        if (scope.length !== request.revisit.files.length) return goals.finish("unrecoverable");
      }
      const result = criteria ? await filters.prepare(criteria, scope, snapshot.files) : undefined;
      if (stale) return;
      if (total) {
        if (!result) return goals.finish("clarify");
        return goals.finish(undefined, {
          scope: "visible", count: result.matching.length, bytes: result.bytes, status, gaps, gap_reasons,
          measured_at: snapshot.measured_at,
          criteria: proposal.criteria, extensions: proposal.criteria.extensions, uncertain: result.uncertain.length,
        });
      }
      if (request.revisit && result?.matching.length !== request.revisit.files.length) {
        return goals.finish("unrecoverable");
      }
      // Only a successful independent search forgets old marks and exclusions.
      // Its undo point retains the exact former view, even for zero matches.
      let after = proposal.action === "show" ? undefined : current;
      if (result && proposal.action !== "show" && (proposal.action !== "narrow" || current)) {
        goals.setProgress(proposal.action === "prepare" ? "preparing" : "selecting");
        const restricted = proposal.action === "prepare" && proposal.target_bytes && current &&
          (current.count > 0 || current.scope || current.excluded.length);
        const action = proposal.action === "narrow" || restricted ? "narrow" :
          proposal.action === "add" ? "add-matching" : "select-matching";
        // An explicit choice of visible files overrides conflicting marks.
        // Automatic references still respect manual exclusions.
        after = await selection.prepare({ action, files: result.matching, scan_status: status },
          visible && current?.count ? null : current);
        if (stale) return;
      }
      // Recheck the frozen marks, including marks inherited from a copy.
      // Never rerank the library to fill a vacated position.
      const removal = proposal.action === "prepare" && proposal.operation !== "copy";
      const setAside = removal ? after?.needs_review?.length ?? 0 : 0;
      if (setAside) {
        after = await selection.prepare({ action: "for-removal" }, after);
        if (stale) return;
      }
      // A prepared edit is only a local snapshot. Wait before committing
      // any marks or opening a draft from an incomplete search.
      const uncertain = (result?.uncertain.length ?? 0) + setAside;
      const exclusions = new Set(after?.excluded);
      const excluded = result?.matching.filter(file => exclusions.has(file.id)).length ?? 0;
      const autoReview = named || (proposal.action === "prepare" && proposal.operation === "delete");
      const incomplete = status === "partial" || (autoReview && after?.scope && after.scope.status !== "complete");
      // For a full, explicitly ranked copy, show coverage in Files and the
      // confirmation panel. A shortfall or exclusion still needs a decision.
      const limit = criteria?.largest ?? criteria?.latest;
      const rankedCopy = proposal.action === "prepare" && proposal.operation === "copy" &&
        !!limit && !proposal.scope && !proposal.target_bytes && !proposal.delete_category &&
        after?.count === limit && result?.matching.length === limit && !excluded;
      if (!rankedCopy && after?.count && proposal.action !== "show" &&
          ((incomplete && (result || autoReview)) || (autoReview && (uncertain || excluded)))) {
        const measurement: FileMeasurement = { scope: "marked", count: after.count, bytes: after.bytes,
          status: incomplete ? "partial" : status, gaps, gap_reasons, uncertain, excluded };
        await new Promise<void>(resolve => goals.setPartial({ measurement, review: resolve, rescan: () => {
          if (stale) return;
          // A library query can be repeated against fresh files. A frozen
          // set or manual selection must never silently expand on rescan.
          if (criteria && !scope && (proposal.action === "select" ||
              (proposal.action === "prepare" && !proposal.target_bytes))) {
            goals.retryScan();
          } else {
            goals.finish("kept");
            refresh();
          }
        }}));
        if (stale) return;
        goals.setPartial(undefined);
      }
      if (proposal.action === "prepare" && named && after?.count && proposal.operation !== "delete" &&
          !proposal.delete_category && !proposal.target_bytes) {
        goals.setProgress("preparing");
        // A missing or ambiguous name leaves an editable draft. Never
        // substitute the last saved folder or submit a confirmation here.
        const preview = await review(after, proposal.operation, undefined, named, undefined, proposal.destination_kind,
          event => { if (!stale) goals.setProgress(event); }).catch(() => null);
        if (stale) return;
        setInitialReview(preview);
      }
      if (request.rescan) scanner.publish(snapshot);
      const nextDraft = criteria ? filters.show(criteria, result, scope) ?? draft : draft;
      if (after !== current) selection.restore(after);
      describe({ text: request.question, criteria: criteria ?? applied });
      remember({ before, after, draft: nextDraft });
      // Narrowing already invalidates the plan. Preserve the operation and destination.
      if (proposal.action !== "narrow") {
        resetReview(n => n + 1);
        suggest(undefined);
      }
      if (proposal.action === "prepare" && (after?.count || proposal.target_bytes)) {
        const keepGoal = proposal.operation !== "delete" && !criteria && suggestion?.target_bytes;
        suggest(keepGoal && !proposal.target_bytes ? { ...proposal, target_bytes: keepGoal } : proposal);
      }
      goals.finish(undefined, after && (setAside || (proposal.action === "prepare" && excluded)) ? {
        scope: "marked", count: after.count, bytes: after.bytes, status, gaps, gap_reasons, uncertain, excluded,
      } : result && criteria ? {
        scope: "visible", count: result.matching.length, bytes: result.bytes, status, gaps, gap_reasons,
        extensions: criteria.extensions, uncertain: result.uncertain.length, rankedCopy,
        view: { criteria, files: result.matching.map(({ id, size, modified }) => ({ id, size, modified })) },
      } : undefined);
    };
    const ready = (fresh: Scan) => void prepare(fresh).catch(() => { if (!stale) goals.finish("fileFailed"); });
    if (request.rescan) {
      goals.setProgress("scanning");
      const cancel = scanner.stage(ready);
      return () => { stale = true; cancel(); };
    }
    ready(scan);
    return () => { stale = true; };
  }, [request, active, busy, draft, applied, current, status, plan, goals?.replacement]);

  return { question, suggestion, initialReview, canUndo, undo: plan && goals ? goals.requestUndo : undo,
    waiting: !!request, revision, setPlan };
}
