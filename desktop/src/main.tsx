import { createRoot } from "react-dom/client";
import "./style.css";
import App from "./App";
import { OperatorSession } from "./OperatorSession";

createRoot(document.getElementById("root")!).render(<OperatorSession><App /></OperatorSession>);
