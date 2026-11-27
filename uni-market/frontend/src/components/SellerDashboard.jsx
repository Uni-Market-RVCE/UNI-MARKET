
import { useEffect, useState } from "react";

import {
  Package,
  Clock,
  CheckCircle,
  RefreshCw
} from "lucide-react";

import { getMyProducts } from "../firestore";
import SecureImage from "./SecureImage";


export default function SellerDashboard({
  currentUser,
  favorites = [],
  onSell
}) {

  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");


  async function loadListings() {

    if (!currentUser) return;

    setLoading(true);
    setError("");

    try {

      const listings = await getMyProducts();

      setProducts(listings);

    } catch (err) {

      setError(err.message);

    } finally {

      setLoading(false);

    }
  }


  useEffect(() => {

    loadListings();

  }, [currentUser]);


  const approved = products.filter(
    product =>
      product.verificationStatus === "APPROVED"
  ).length;

  const pending = products.filter(
    product =>
      product.verificationStatus === "PENDING_REVIEW"
  ).length;


  const statusMessages = {
    APPROVED:
      "Your listing has passed verification.",

    PENDING_REVIEW:
      "Your product is awaiting administrator review.",

    REJECTED:
      "Your product did not pass manual verification.",

    CHANGES_REQUESTED:
      "Review the administrator's remarks before submitting a corrected listing."
  };


  return (

    <section className="management-dashboard">

      <div className="management-heading">

        <div>

          <span className="eyebrow">
            STUDENT DASHBOARD
          </span>

          <h1>My Dashboard</h1>

          <p>
            Track your listings and verification status.
          </p>

        </div>

        <button
          className="management-button"
          onClick={loadListings}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </div>


      <div className="management-stats">

        {[
          ["My Listings", products.length, Package],
          ["Approved", approved, CheckCircle],
          ["Pending Review", pending, Clock],
          ["Saved Items", favorites.length, Package]
        ].map(([label, value, Icon]) => (

          <div
            key={label}
            className="management-stat"
          >

            <Icon size={24} color="#15803d" />

            <p>{label}</p>

            <h2>{value}</h2>

          </div>

        ))}

      </div>


      <div className="management-heading">

        <h2>My Product Listings</h2>

        <button
          className="management-button"
          onClick={onSell}
        >
          + Sell an Item
        </button>

      </div>


      {error && (

        <div className="management-error">
          {error}
        </div>

      )}


      {loading ? (

        <p>Loading your listings...</p>

      ) : products.length === 0 ? (

        <div className="management-empty">

          <Package size={36} />

          <h3>No listings yet</h3>

          <p>
            Submit your first product to get started.
          </p>

        </div>

      ) : (

        <div className="management-list">

          {products.map(product => (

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

                <p>Category: {product.category}</p>

                <p>Condition: {product.condition}</p>

                <p>{product.description}</p>

                <p>
                  Availability: {
                    product.availabilityStatus || "N/A"
                  }
                </p>


                <div className="management-report">

                  <strong>Verification Update</strong>

                  <p>
                    {statusMessages[
                      product.verificationStatus
                    ] || "Verification status unavailable."}
                  </p>

                  {product.aiIssues?.length > 0 && (

                    <div className="management-issues">

                      {product.aiIssues.map(issue => (

                        <span key={issue}>
                          {issue.replaceAll("_", " ")}
                        </span>

                      ))}

                    </div>

                  )}

                </div>


                {product.adminRemarks && (

                  <div className="management-report">

                    <strong>Administrator Remarks</strong>

                    <p>{product.adminRemarks}</p>

                  </div>

                )}

              </div>

            </article>

          ))}

        </div>

      )}

    </section>

  );
}
