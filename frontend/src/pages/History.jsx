import { useRef, useState } from "react";
import { deleteResult, fromFile, loadHistory, saveResult, toFile, topInterests } from "../history.js";
import { label } from "../labels.js";

// Past results saved in this browser, with download and upload so a
// student can keep a copy or move it to another device.
export default function History({ onOpen, onBack }) {
  const [list, setList] = useState(loadHistory);
  const [error, setError] = useState(null);
  const upload = useRef(null);

  function download(entry) {
    const blob = new Blob([toFile(entry)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `vice-results-${entry.savedAt.slice(0, 10)}.json`;
    document.body.append(a);
    a.click();
    a.remove();
    // Give the browser time to start the download before freeing the file.
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function remove(entry) {
    if (!window.confirm("Delete this saved result from this browser?")) return;
    deleteResult(entry.id);
    setList(loadHistory());
  }

  async function onUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    try {
      const entry = fromFile(await file.text());
      saveResult(entry);
      setList(loadHistory());
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <section className="history">
      <h2>My results</h2>
      <p className="hint">
        Results are saved in this browser only, each time you open your
        matches. Download a file to keep a copy or open it on another device.
      </p>

      {list.length === 0 ? (
        <p>No saved results yet. Finish the assessment to see your first one here.</p>
      ) : (
        <ul className="history-list">
          {list.map((entry) => (
            <li key={entry.id} className="history-item">
              <div>
                <strong>
                  {new Date(entry.savedAt).toLocaleString(undefined, {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </strong>
                <span className="hint">
                  Top interests: {topInterests(entry.profile, label).join(", ")}
                </span>
              </div>
              <div className="history-actions">
                <button className="primary" onClick={() => onOpen(entry)}>
                  Open
                </button>
                <button onClick={() => download(entry)}>Download</button>
                <button className="link" onClick={() => remove(entry)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <p>
        <button onClick={() => upload.current.click()}>Upload a results file</button>
        <input
          ref={upload}
          type="file"
          accept="application/json,.json"
          hidden
          onChange={onUpload}
        />
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <button onClick={onBack}>Back</button>
    </section>
  );
}
