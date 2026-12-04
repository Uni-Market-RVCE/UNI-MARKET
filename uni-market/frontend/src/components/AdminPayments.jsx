import { useEffect, useState } from "react";

import {
  CreditCard,
  RefreshCw,
  CheckCircle,
  Clock,
  AlertTriangle
} from "lucide-react";

import {
  getAdminPaymentSessions,
  getAdminPaymentDetails,
  reconcileAdminPayment
} from "../api";


function formatAmount(amount) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR"
  }).format((amount || 0) / 100);
}


function formatDate(value) {
  if (!value) return "N/A";

  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata"
  });
}


function formatStatus(value) {
  return (value || "UNKNOWN").replaceAll("_", " ");
}


export default function AdminPayments({ currentUser }) {

  const [sessions, setSessions] = useState([]);
  const [filter, setFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");


  async function loadSessions() {

    setLoading(true);
    setError("");

    try {

      const result = await getAdminPaymentSessions(
        currentUser,
        "ALL"
      );

      setSessions(result.sessions || []);

    } catch (err) {

      setError(err.message);
      setSessions([]);

    } finally {

      setLoading(false);

    }
  }


  useEffect(() => {

    loadSessions();

  }, [currentUser]);


  async function inspectSession(session) {

    setProcessing(session.id);
    setError("");
    setMessage("");
    setSelected(null);

    try {

      const result = await getAdminPaymentDetails(
        currentUser,
        session.id
      );

      setSelected(result);

    } catch (err) {

      setError(err.message);

    } finally {

      setProcessing(null);

    }
  }


  async function reconcileSession(session) {

    if (!session.canReconcile) return;

    const confirmed = window.confirm(
      `Reconcile the captured payment for "${session.productName}"?`
    );

    if (!confirmed) return;

    setProcessing(session.id);
    setError("");
    setMessage("");

    try {

      const result = await reconcileAdminPayment(
        currentUser,
        session.id
      );

      setMessage(
        result.message || "Payment reconciled successfully."
      );

      setSelected(null);

      await loadSessions();

    } catch (err) {

      setError(err.message);
      setSelected(null);

    } finally {

      setProcessing(null);

    }
  }


  function requiresAttention(session) {

    return (
      session.state === "CREATING" ||
      session.state === "REVIEW_REQUIRED" ||
      (
        session.state === "OPEN" &&
        session.expired
      )
    );
  }


  const stats = [
    {
      label: "Total Checkouts",
      value: sessions.length,
      icon: CreditCard,
      color: "#334155"
    },
    {
      label: "Successful Payments",
      value: sessions.filter(
        item => item.state === "PAID"
      ).length,
      icon: CheckCircle,
      color: "#15803d"
    },
    {
      label: "Pending Payments",
      value: sessions.filter(
        item => item.state === "OPEN" && !item.expired
      ).length,
      icon: Clock,
      color: "#b45309"
    },
    {
      label: "Requires Attention",
      value: sessions.filter(
        requiresAttention
      ).length,
      icon: AlertTriangle,
      color: "#dc2626"
    }
  ];


  const filteredSessions = sessions.filter(session => {

    if (filter === "ALL") return true;

    if (filter === "ATTENTION") {
      return requiresAttention(session);
    }

    return session.state === filter;
  });


  return (

    <div className="payment-management">

      <div className="management-heading">

        <div>

          <span className="eyebrow">
            RAZORPAY TEST MODE
          </span>

          <h2>
            <CreditCard size={24} />
            {" "}Payment Management
          </h2>

          <p>
            Inspect checkout sessions and reconcile
            confirmed payments.
          </p>

        </div>

        <button
          className="management-button"
          disabled={loading || processing !== null}
          onClick={() => {
            setSelected(null);
            setMessage("");
            loadSessions();
          }}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </div>


      <div className="management-stats">

        {stats.map(card => {

          const Icon = card.icon;

          return (

            <div
              className="management-stat"
              key={card.label}
            >

              <Icon
                color={card.color}
                size={24}
              />

              <p>{card.label}</p>

              <h2 style={{ color: card.color }}>
                {loading ? "—" : card.value}
              </h2>

            </div>

          );
        })}

      </div>


      <div className="management-report">

        <strong>Checkout policy</strong>

        <p>
          Buyers have a fixed 15-minute checkout window.
          Closing the payment popup does not reset the timer.
        </p>

        <p>
          Expired reservations remain locked until
          payment status can be safely resolved.
        </p>

      </div>


      <div className="management-filters">

        {[
          ["ALL", "All Checkouts"],
          ["PAID", "Paid"],
          ["OPEN", "Open"],
          ["CREATING", "Creating"],
          ["ATTENTION", "Requires Attention"],
          ["CLOSED", "Closed"]
        ].map(([value, label]) => (

          <button
            key={value}
            className={filter === value ? "active" : ""}
            disabled={processing !== null}
            onClick={() => {
              setFilter(value);
              setSelected(null);
            }}
          >
            {label}
          </button>

        ))}

      </div>


      {error && (
        <div className="management-error">
          {error}
        </div>
      )}


      {message && (
        <div className="management-success">
          {message}
        </div>
      )}


      {loading ? (

        <p>Loading payment sessions...</p>

      ) : filteredSessions.length === 0 ? (

        <div className="management-empty">
          No checkout sessions found.
        </div>

      ) : (

        <div className="management-list">

          {filteredSessions.map(session => (

            <article
              key={session.id}
              className="management-stat"
            >

              <div className="management-heading">

                <div>

                  <h2>{session.productName}</h2>

                  <h3>{formatAmount(session.amount)}</h3>

                  <strong>
                    {formatStatus(session.state)}
                  </strong>

                </div>

                <button
                  className="management-button"
                  disabled={processing !== null}
                  onClick={() => inspectSession(session)}
                >
                  {processing === session.id
                    ? "Checking..."
                    : "Inspect Payment"}
                </button>

              </div>


              <p>
                Checkout expires: {
                  formatDate(session.expiresAt)
                }
              </p>

              <p>
                Razorpay order: {
                  session.gatewayOrder || "Not assigned"
                }
              </p>

              <p>
                Payment ID: {
                  session.paymentId || "Not recorded"
                }
              </p>

              <p>
                Receipt reference: {
                  session.receipt || "N/A"
                }
              </p>


              {session.expired &&
                session.state !== "PAID" &&
                session.state !== "CLOSED" && (

                  <p className="management-warning">
                    Checkout window expired.
                    Reservation requires reconciliation.
                  </p>

                )}


              {selected?.id === session.id && (

                <div className="management-report">

                  <h3>Payment Inspection</h3>

                  <p>
                    Assessment: {
                      formatStatus(selected.assessment)
                    }
                  </p>

                  <p>
                    Gateway status: {
                      selected.gatewayStatus || "N/A"
                    }
                  </p>


                  {selected.payments?.length > 0 ? (

                    selected.payments.map(payment => (

                      <div
                        className="management-report"
                        key={payment.id}
                      >

                        <p>
                          Payment ID: {payment.id}
                        </p>

                        <p>
                          Amount: {
                            formatAmount(payment.amount)
                          }
                        </p>

                        <p>
                          Status: {
                            formatStatus(payment.status)
                          }
                        </p>

                        <p>
                          Method: {
                            payment.method || "N/A"
                          }
                        </p>

                      </div>

                    ))

                  ) : (

                    <p>
                      No payment attempts returned
                      by this inspection.
                    </p>

                  )}


                  {selected.canReconcile ? (

                    <button
                      className="approve-button"
                      disabled={processing !== null}
                      onClick={() =>
                        reconcileSession(selected)
                      }
                    >
                      Reconcile Captured Payment
                    </button>

                  ) : (

                    <p>
                      Automatic reconciliation is not
                      available for this session.
                    </p>

                  )}


                  <button
                    className="management-button"
                    disabled={processing !== null}
                    onClick={() => setSelected(null)}
                  >
                    Close Details
                  </button>

                </div>

              )}

            </article>

          ))}

        </div>

      )}

    </div>

  );
}