import { useEffect, useState } from "react";
import { lockerApi } from "../lockerApi";

export default function AdminIssueReports({ currentUser }) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadReports() {
      setLoading(true);
      setError("");
      setReports([]);

      try {
        const result = await lockerApi.issueReports();

        if (!Array.isArray(result.reports)) {
          throw new Error("Invalid issue report response.");
        }

        if (active) setReports(result.reports);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadReports();

    return () => {
      active = false;
    };
  }, [currentUser?.uid, refresh]);

  return (
    <section className="management-dashboard">
      <div className="management-heading">
        <div>
          <span className="eyebrow">LOCKER MANAGEMENT</span>
          <h1>Issue Reports</h1>
          <p>Review issues reported during product inspection.</p>
        </div>

        <button
          type="button"
          className="management-button"
          disabled={loading}
          onClick={() => setRefresh(value => value + 1)}
        >
          Refresh
        </button>
      </div>

      {error && (
        <p className="management-error" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p>Loading issue reports...</p>
      ) : !error && reports.length === 0 ? (
        <div className="management-empty">
          <h3>No issue reports</h3>
          <p>Reported product and locker issues will appear here.</p>
        </div>
      ) : (
        <div className="management-list">
          {reports.map(report => (
            <article
              key={report.reportId}
              className="locker-panel"
            >
              <h3>
                {(report.category || "Issue").replaceAll("_", " ")}
              </h3>

              <p><strong>Status:</strong> {report.status}</p>
              <p><strong>Report ID:</strong> {report.reportId}</p>
              <p><strong>Product ID:</strong> {report.productId}</p>
              <p><strong>Locker:</strong> {report.lockerId}</p>

              <div className="management-report">
                <strong>Reported issue</strong>
                <p style={{ whiteSpace: "pre-wrap" }}>
                  {report.description}
                </p>
              </div>

              {report.status === "OPEN" && (
                <p className="locker-error">
                  Manual administrator review required.
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
