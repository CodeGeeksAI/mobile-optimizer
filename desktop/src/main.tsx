import { createRoot } from "react-dom/client";
import App from "./App";
import { OperatorSession } from "./OperatorSession";
import "./style.css";

createRoot(document.getElementById("root")!).render(<OperatorSession><App /></OperatorSession>);
