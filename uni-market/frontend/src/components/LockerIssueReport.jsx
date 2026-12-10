import { useState, useRef } from "react";
import issueConfig from "../issueConfig.json";

export default function LockerIssueReport({
  onReport,
  disabled
}) {
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const submitting = useRef(false);

  if (!open) {
    return (
      <button
        type="button"
        className="locker-action locker-danger"
        disabled={disabled}
        onClick={() => setOpen(true)}
      >
        Report Issue
      </button>
    );
  }

  return (
    <div className="locker-report">
      <strong>Report a product or locker issue</strong>

      <p>
        Reporting an issue will suspend the transaction
        for administrator review.
      </p>

      <select
        value={category}
        disabled={disabled}
        onChange={e => setCategory(e.target.value)}
      >
        <option value="">Select issue category</option>

        {issueConfig.categories.map(value => (
          <option key={value} value={value}>
            {value.replaceAll("_", " ")}
          </option>
        ))}
      </select>

      <textarea
        rows={4}
        placeholder="Describe the issue..."
        value={description}
        maxLength={issueConfig.maxLength}
        disabled={disabled}
        onChange={e => setDescription(e.target.value)}
      />

      <button
        type="button"
        className="locker-action locker-danger"
        disabled={
          disabled ||
          !category ||
          description.trim().length < issueConfig.minLength
        }
        onClick={async () => {
          if (submitting.current) return;

          if (!window.confirm(
            "Submit this issue for administrator review?"
          )) return;

          submitting.current = true;

          try {
            await onReport(category, description.trim());
          } finally {
            submitting.current = false;
          }
        }}
      >
        Submit Issue Report
      </button>

      <button
        type="button"
        className="locker-action"
        disabled={disabled}
        onClick={() => setOpen(false)}
      >
        Back
      </button>
    </div>
  );
}
