import AdminIssueReports from "./AdminIssueReports";
import { lockerEnabled } from "../lockerFeatures";
import { API_BASE_URL } from "../config";

import { useEffect, useState } from "react";

import {
  ShieldCheck,
  RefreshCw,
  Package,
  CheckCircle,
  Clock,
  XCircle,
  CreditCard,
} from "lucide-react";

import SecureImage from "./SecureImage";
import AdminPayments from "./AdminPayments";

import {
  getAdminProfile,
  getAdminStats,
  getAdminProducts,
  reviewProduct
} from "../api";


function ProductModeration({
  currentUser,
  onProductsUpdated
}) {

  const [products, setProducts] = useState([]);
  const [stats, setStats] = useState({});
  const [filter, setFilter] = useState("PENDING_REVIEW");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [remarks, setRemarks] = useState({});
  const [processing, setProcessing] = useState(null);


  async function loadDashboard() {

    setLoading(true);
    setError("");

    try {

      await getAdminProfile(currentUser);

      const [statsResult, productsResult] =
        await Promise.all([
          getAdminStats(currentUser),
          getAdminProducts(currentUser, filter)
        ]);

      setStats(statsResult);
      setProducts(productsResult.products);

    } catch (err) {

      setError(err.message);
      setProducts([]);

    } finally {

      setLoading(false);

    }
  }


  useEffect(() => {

    loadDashboard();

  }, [currentUser, filter]);


  async function handleReview(product, action) {

    const reason = remarks[product.id]?.trim();

    if (!reason) {
      setError("Please enter review remarks.");
      return;
    }

    const confirmed = window.confirm(
      `Confirm ${action} for "${product.name}"?`
    );

    if (!confirmed) return;

    setProcessing(product.id);
    setError("");
    setMessage("");

    try {

      const result = await reviewProduct(
        currentUser,
        product.id,
        action,
        reason
      );

      setMessage(result.message);

      setRemarks(previous => ({
        ...previous,
        [product.id]: ""
      }));

      await loadDashboard();

      if (onProductsUpdated) {
        await onProductsUpdated();
      }

    } catch (err) {

      setError(err.message);

    } finally {

      setProcessing(null);

    }
  }


  const statCards = [
    {
      label: "Total Listings",
      value: stats.total,
      icon: Package,
      color: "#334155"
    },
    {
      label: "Approved",
      value: stats.approved,
      icon: CheckCircle,
      color: "#15803d"
    },
    {
      label: "Pending Review",
      value: stats.pending,
      icon: Clock,
      color: "#b45309"
    },
    {
      label: "Rejected",
      value: stats.rejected,
      icon: XCircle,
      color: "#dc2626"
    },
    {
      label: "Changes Requested",
      value: stats.changesRequested,
      icon: RefreshCw,
      color: "#2563eb"
    }
  ];


  return (

    <section className="management-dashboard">

      <div className="management-heading">

        <div>

          <span className="eyebrow">
            RESTRICTED ADMINISTRATOR ACCESS
          </span>

          <h1>
            <ShieldCheck size={30} />
            {" "}Admin Verification Dashboard
          </h1>

          <p>
            Review and manage Uni-Market listings.
          </p>

        </div>

        <button
          className="management-button"
          onClick={loadDashboard}
          disabled={loading || processing !== null}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </div>


      <div className="management-stats">

        {statCards.map(card => {

          const Icon = card.icon;

          return (
            <div
              className="management-stat"
              key={card.label}
            >

              <Icon color={card.color} size={24} />

              <p>{card.label}</p>

              <h2 style={{ color: card.color }}>
                {card.value ?? "—"}
              </h2>

            </div>
          );
        })}

      </div>


      <div className="management-filters">

        {[
          ["PENDING_REVIEW", "Pending"],
          ["APPROVED", "Approved"],
          ["REJECTED", "Rejected"],
          ["CHANGES_REQUESTED", "Changes Requested"],
          ["ALL", "All Products"]
        ].map(([value, label]) => (

          <button
            key={value}
            className={
              filter === value ? "active" : ""
            }
            disabled={processing !== null}
            onClick={() => {
              setFilter(value);
              setMessage("");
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

        <p>Loading product listings...</p>

      ) : products.length === 0 ? (

        <div className="management-empty">
          No products found in this section.
        </div>

      ) : (

        <div className="management-list">

          {products.map(product => {

            const report = product.aiReport || {};
            const duplicate = report.duplicate_report || {};
            const quality = report.image_quality || {};
            const condition = report.condition_report || {};

            const issues = product.aiIssues || [];

            const duplicateFlag = issues.includes(
              "POSSIBLE_DUPLICATE_IMAGE"
            );

            const ownListing =
              product.sellerId === currentUser?.uid;

            const pending =
              product.verificationStatus ===
                "PENDING_REVIEW";

            return (

              <article
                className="management-product"
                key={product.id}
              >

                <div className="management-image">

                  <SecureImage
                    src={product.image}
                    alt={product.name}
                  />

                </div>


                <div className="management-details">

                  <span
                    className={`management-status ${
                      product.verificationStatus
                    }`}
                  >
                    {product.verificationStatus}
                  </span>

                  <h2>{product.name}</h2>

                  <h3>₹{product.price}</h3>

                  <p>
                    Category: {product.category}
                  </p>

                  <p>
                    Condition: {product.condition}
                  </p>

                  <p>
                    Seller: {product.sellerUsername}
                  </p>

                  <p>{product.description}</p>


                  <div className="management-report">

                    <h3>AI Verification Report</h3>

                    <p>
                      AI decision: {product.aiDecision || "N/A"}
                    </p>

                    <p>
                      Detected product: {
                        report.predicted_product || "N/A"
                      }
                    </p>

                    <p>
                      Image quality: {
                        quality.status || "N/A"
                      }
                    </p>

                    <p>
                      Detected condition: {
                        condition.predicted_condition || "N/A"
                      }
                    </p>

                    <p>
                      Duplicate detected: {
                        duplicate.duplicate_found
                          ? "Yes"
                          : duplicate.duplicate_found === false
                            ? "No"
                            : "N/A"
                      }
                    </p>

                    {issues.length > 0 ? (

                      <div className="management-issues">

                        {issues.map(issue => (

                          <span key={issue}>
                            {issue.replaceAll("_", " ")}
                          </span>

                        ))}

                      </div>

                    ) : (

                      <p>No AI issues recorded.</p>

                    )}

                  </div>


                  {duplicate.matched_images?.length > 0 && (

                    <div>

                      <h3>Historical Image Matches</h3>

                      <div className="duplicate-grid">

                        {duplicate.matched_images.map(match => (

                          <div key={match.filename}>

                            <SecureImage
                              src={`${API_BASE_URL}/uploads/${encodeURIComponent(match.filename)}`}
                              alt="Historical matching image"
                            />

                            <small>
                              Hash distance: {
                                match.hamming_distance
                              }
                            </small>

                          </div>

                        ))}

                      </div>

                    </div>

                  )}


                  {product.adminRemarks && (

                    <div className="management-report">
                      <strong>Previous review remarks</strong>
                      <p>{product.adminRemarks}</p>
                    </div>

                  )}


                  {pending && (

                    <div className="management-review">

                      {ownListing && (

                        <p className="management-error">
                          You cannot moderate your own listing.
                        </p>

                      )}

                      {duplicateFlag && (

                        <p className="management-warning">
                          Approval is blocked because a
                          possible duplicate was detected.
                        </p>

                      )}

                      <textarea
                        placeholder="Enter moderation remarks..."
                        value={remarks[product.id] || ""}
                        disabled={ownListing || processing !== null}
                        maxLength={1000}
                        onChange={event =>
                          setRemarks(previous => ({
                            ...previous,
                            [product.id]: event.target.value
                          }))
                        }
                      />

                      <div className="management-actions">

                        <button
                          className="approve-button"
                          disabled={
                            ownListing ||
                            duplicateFlag ||
                            processing !== null
                          }
                          onClick={() =>
                            handleReview(product, "APPROVE")
                          }
                        >
                          Approve
                        </button>

                        <button
                          className="changes-button"
                          disabled={
                            ownListing ||
                            processing !== null
                          }
                          onClick={() =>
                            handleReview(
                              product,
                              "REQUEST_CHANGES"
                            )
                          }
                        >
                          Request Changes
                        </button>

                        <button
                          className="reject-button"
                          disabled={
                            ownListing ||
                            processing !== null
                          }
                          onClick={() =>
                            handleReview(product, "REJECT")
                          }
                        >
                          Reject
                        </button>

                      </div>

                      {processing === product.id && (
                        <p>Recording decision...</p>
                      )}

                    </div>

                  )}

                </div>

              </article>

            );
          })}

        </div>

      )}

    </section>
  );
}

export default function AdminDashboard({
  currentUser,
  onProductsUpdated
}) {

  const [activeSection, setActiveSection] =
    useState("MODERATION");

  return (

    <div className="admin-panel-wrapper">

      <div className="admin-section-navigation">
        {lockerEnabled && (
          <button
            className={
              activeSection === "ISSUES"
                ? "admin-section-tab active"
                : "admin-section-tab"
            }
            onClick={() => setActiveSection("ISSUES")}
          >
            Issue Reports
          </button>
        )}


        <button
          className={
            activeSection === "MODERATION"
              ? "admin-section-tab active"
              : "admin-section-tab"
          }
          onClick={() =>
            setActiveSection("MODERATION")
          }
        >
          <ShieldCheck size={20} />
          Product Moderation
        </button>

        <button
          className={
            activeSection === "PAYMENTS"
              ? "admin-section-tab active"
              : "admin-section-tab"
          }
          onClick={() =>
            setActiveSection("PAYMENTS")
          }
        >
          <CreditCard size={20} />
          Payment Management
        </button>

      </div>

      {activeSection === "ISSUES" && lockerEnabled ? (
        <AdminIssueReports
          key={currentUser?.uid}
          currentUser={currentUser}
        />
      ) : activeSection === "MODERATION" ? (

        <ProductModeration
          currentUser={currentUser}
          onProductsUpdated={onProductsUpdated}
        />

      ) : (

        <section className="management-dashboard">

          <AdminPayments
            currentUser={currentUser}
          />

        </section>

      )}

    </div>

  );
}