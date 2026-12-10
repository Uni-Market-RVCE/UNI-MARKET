import { lockerEnabled } from "./lockerFeatures";
import LockerControls from "./components/LockerControls";
import { hardwareMode } from "./firebase";
import PurchasePanel from "./components/PurchasePanel";
import {
  subscribeToMarketplace,
  subscribeToFavorites,
  toggleProductFavorite
} from "./marketplace";
import AdminDashboard from "./components/AdminDashboard";
import SellerDashboard from "./components/SellerDashboard";
import { useEffect, useMemo, useState } from "react";
import SecureImage from "./components/SecureImage";
import AvailabilityBadge from "./components/AvailabilityBadge";
import {
  checkBackend,
  getWelcomeMessage,
  submitProduct
} from "./api";
import {
  loginStudent,
  registerStudent,
  resetStudentPassword,
  changeStudentPassword
} from "./auth";
import { onAuthStateChanged, signOut } from "firebase/auth";
import { auth } from "./firebase";

import {
  getUserProfile
} from "./firestore";
import {
  Search,
  ShoppingBag,
  BookOpen,
  Laptop,
  FlaskConical,
  Pencil,
  Shirt,
  Recycle,
  Plus,
  Heart,
  ArrowRight,
  Menu,
  X,
  Package,
GraduationCap,
ShieldCheck
} from "lucide-react";

import "./App.css";
import rvceCampus from "./assets/rvce-campus.jpg";



const categories = [
  { name: "All Items", icon: Package },
  { name: "Books", icon: BookOpen },
  { name: "Electronics", icon: Laptop },
  { name: "Lab Equipment", icon: FlaskConical },
  { name: "Stationery", icon: Pencil },
  { name: "Accessories", icon: Shirt }
];


function App() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All Items");
  const [favorites, setFavorites] = useState([]);
  
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [page, setPage] = useState("home");
  const [scrollTarget, setScrollTarget] = useState(null);
  const [currentUsername, setCurrentUsername] = useState("");

  // Firebase authentication
  const [currentUser, setCurrentUser] = useState(null);
  const [isAdmin, setIsAdmin] = useState(false);

  // Firestore products
  const [products, setProducts] = useState([]);
  const [productsLoading, setProductsLoading] = useState(true);
  const [productsError, setProductsError] = useState("");

  // Backend connection status
  const [backendStatus, setBackendStatus] = useState("Checking...");
  const [backendMessage, setBackendMessage] = useState("");

  // Listen for authentication changes
  

// Listen for authentication changes

useEffect(() => {

  let active = true;
  let authVersion = 0;

  const unsubscribe = onAuthStateChanged(
    auth,
    async (user) => {

      const version = ++authVersion;

      setCurrentUser(user);
      setCurrentUsername("");
      setIsAdmin(false);
      setSelectedProduct(null);

      if (!user) {
        setPage("home");
        return;
      }

      // Check administrator privileges

      try {

        const tokenResult = await user.getIdTokenResult(true);

        const adminAccess =
          user.emailVerified &&
          tokenResult.claims.admin === true &&
          user.email?.toLowerCase() ===
            "aditigupta.cy26@rvce.edu.in";

        if (active && version === authVersion) {
          setIsAdmin(adminAccess);
        }

      } catch (error) {

        console.error(
          "Administrator authorization failed:",
          error
        );

      }

      // Load anonymous username

      try {

        const profile = await getUserProfile(user.uid);

        if (active && version === authVersion) {

          if (profile?.username) {
            setCurrentUsername(profile.username);
          }

        }

      } catch (error) {

        console.error(
          "Could not load student username:",
          error
        );

      }
    }
  );

  return () => {
    active = false;
    unsubscribe();
  };

}, []);



  // Connect to FastAPI backend
  useEffect(() => {
    async function connectToBackend() {
      try {
        const health = await checkBackend();
        const welcome = await getWelcomeMessage();

        if (health.status === "running") {
          setBackendStatus("Connected");
          setBackendMessage(welcome.message);
        }
      } catch (error) {
        console.error("Backend connection error:", error);
        setBackendStatus("Disconnected");
        setBackendMessage("Unable to connect to the backend.");
      }
    }

    connectToBackend();
  }, []);

  // Live marketplace products from Firestore
  useEffect(() => {
    if (!currentUser || !currentUser.emailVerified) {
      setProducts([]);
      setProductsLoading(false);
      setProductsError("");
      return;
    }

    let active = true;
    setProductsLoading(true);
    setProductsError("");

    const unsubscribe = subscribeToMarketplace(
      (updatedProducts) => {
        if (!active) return;
        setProducts(updatedProducts);
        setProductsLoading(false);
        setProductsError("");
      },
      (error) => {
        if (!active) return;
        console.error("Marketplace subscription failed:", error);
        setProductsError(error.message);
        setProductsLoading(false);
      }
    );

    return () => {
      active = false;
      unsubscribe();
    };
  }, [currentUser]);

  // Persistent favourites for the signed-in student
  useEffect(() => {
    setFavorites([]);
    if (!currentUser?.emailVerified) return;
    let active = true;
    const unsubscribe = subscribeToFavorites(
      currentUser.uid,
      (ids) => { if (active) setFavorites(ids); },
      (error) => { if (active) console.error("Could not load favourites:", error); }
    );
    return () => { active = false; unsubscribe(); };
  }, [currentUser]);

  // Synchronize an open modal with live marketplace data
  useEffect(() => {
    setSelectedProduct(previous => previous
      ? products.find(product => product.id === previous.id) || null
      : null);
  }, [products]);
  // Handle homepage navigation and smooth scrolling
  useEffect(() => {
    if (page !== "home" || !scrollTarget) return;

    if (scrollTarget === "marketplace") {
      document.getElementById("marketplace")
        ?.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
    } else if (scrollTarget === "top") {
      window.scrollTo({
        top: 0,
        behavior: "smooth"
      });
    }

    setScrollTarget(null);

  }, [page, scrollTarget]);

  function navigateToHome() {
    setPage("home");
    setScrollTarget("top");
    setMobileMenu(false);
  }

  function navigateToMarketplace() {
    setCategory("All Items");
    setPage("home");
    setScrollTarget("marketplace");
    setMobileMenu(false);
  }
  // Search and category filtering
  const filteredProducts = useMemo(() => {
    return products.filter((product) => {
      const matchesSearch = (product.name || "")
        .toLowerCase()
        .includes(search.toLowerCase());

      const matchesCategory =
        category === "All Items" ||
        product.category === category;

      return matchesSearch && matchesCategory;
    });
  }, [products, search, category]);


  async function toggleFavorite(id) {
    if (!currentUser?.emailVerified) {
      alert("Please log in with your verified RVCE account.");
      return;
    }
    try {
      await toggleProductFavorite(id);
    } catch (error) {
      console.error(error);
      alert(error.message || "Could not update favourites.");
    }
  }

  return (
    <div className="app">
      <div
  style={{
    padding: "10px 20px",
    background: backendStatus === "Connected" ? "#dcfce7" : "#fef3c7",
    color: backendStatus === "Connected" ? "#166534" : "#92400e",
    textAlign: "center",
    fontSize: "14px",
    fontWeight: "600"
  }}
>
  Backend Status: {backendStatus}
  {backendMessage && ` — ${backendMessage}`}
</div>

      {/* NAVIGATION */}
      <header className="navbar">
        <a
          className="brand"
          href="#"
          onClick={() => setPage("home")}
        >
          <span className="brand-icon">
            <Recycle size={25} />
          </span>

          <span>
            Uni<span className="brand-highlight">Market</span>
          </span>
        </a>

        <nav className={mobileMenu ? "nav-links open" : "nav-links"}>
          <button onClick={navigateToHome}>
            Home
          </button>

          <button onClick={navigateToMarketplace}>
            Marketplace
          </button>

          <button onClick={() => setPage("sell")}>
            Sell an Item
          </button>

          <button onClick={() => setPage("dashboard")}>
            My Dashboard
          </button>
          {currentUser?.emailVerified && (
            <button
              onClick={() => {
                setPage("security");
                setMobileMenu(false);
              }}
            >
              Account Security
            </button>
          )}
          {isAdmin && (
  <button
    onClick={() => setPage("admin")}
    style={{
      display: "flex",
      alignItems: "center",
      gap: "6px",
      color: "#15803d",
      fontWeight: "700"
    }}
  >
    <ShieldCheck size={18} />
    Admin Panel
  </button>
)}
        </nav>

        <div className="nav-actions">
         {currentUser ? (
  <>
    <span style={{ fontSize: "13px", fontWeight: "600" }}>
      {currentUsername || "RVCE Student"}
    </span>

    <button
      className="login-btn"
      onClick={async () => {
        await signOut(auth);
        setPage("home");
      }}
    >
      Log Out
    </button>
  </>
) : (
  <>
    <button
      className="login-btn"
      onClick={() => setPage("login")}
    >
      Log In
    </button>

    <button
      className="signup-btn"
      onClick={() => setPage("signup")}
    >
      Sign Up
    </button>
  </>
)}
        </div>

        <button
          className="mobile-menu"
          onClick={() => setMobileMenu(!mobileMenu)}
        >
          {mobileMenu ? <X /> : <Menu />}
        </button>
      </header>

      {/* HOMEPAGE */}
      {page === "home" && (
        <>
          <section className="hero">

            <div className="hero-content">
              <div className="hero-tag">
                <Recycle size={15} />
                THE STUDENT CIRCULAR ECONOMY
              </div>

              <h1>
                Give your old stuff
                <br />
                a <span>new purpose.</span>
              </h1>

              <p>
                Buy and sell essentials within your campus.
                Save money, reduce waste, and help fellow students.
              </p>

              <div className="hero-buttons">
                <button
                  className="primary-btn"
                  onClick={navigateToMarketplace}
                >
                  Explore Marketplace
                  <ArrowRight size={18} />
                </button>

                <button
                  className="secondary-btn"
                  onClick={() => setPage("sell")}
                >
                  <Plus size={18} />
                  Sell an Item
                </button>
              </div>

              <div className="hero-stats">
                <div>
                  <strong>100%</strong>
                  <span>Student focused</span>
                </div>

                <div>
                  <strong>Reuse</strong>
                  <span>Reduce waste</span>
                </div>

                <div>
                  <strong>Save</strong>
                  <span>More money</span>
                </div>
              </div>
            </div>

            <div className="hero-visual">
              <div className="hero-image-card">
                <img
                  src={rvceCampus}
                  alt="RV College of Engineering campus entrance"
                />

                <div className="floating-card">
                  <span className="floating-icon">
                    <Recycle size={21} />
                  </span>

                  <div>
                    <strong>Reuse. Resell. Repeat.</strong>
                    <small>Make campus sustainable.</small>
                  </div>
                </div>
              </div>
            </div>

          </section>

          {/* MARKETPLACE */}
          <section className="marketplace-section" id="marketplace">

            <div className="section-heading">
              <div>
                <span className="eyebrow">CAMPUS MARKETPLACE</span>

                <h2>Find what you need.</h2>

                <p>
                  Affordable essentials, shared by students like you.
                </p>
              </div>

              <button
                className="text-link"
                onClick={() => setCategory("All Items")}
              >
                View all items
                <ArrowRight size={17} />
              </button>
            </div>

            {/* SEARCH */}
            <div className="search-bar">
              <Search size={21} />

              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search for books, calculators, lab coats..."
              />
            </div>

            {/* CATEGORIES */}
            <div className="category-list">
              {categories.map(({ name, icon: Icon }) => (
                <button
                  key={name}
                  className={
                    category === name
                      ? "category-chip active"
                      : "category-chip"
                  }
                  onClick={() => setCategory(name)}
                >
                  <Icon size={18} />
                  {name}
                </button>
              ))}
            </div>

            <div className="product-toolbar">
              <div className="tabs">
                <button className="tab active">
                  All Products
                </button>
              </div>

              <span className="result-count">
                {filteredProducts.filter(p => p.availabilityStatus === "AVAILABLE").length} items available
              </span>
            </div>

            {/* PRODUCT GRID */}
            <div className="product-grid">
              {filteredProducts.map((product) => (
                <article className="product-card" key={product.id}>

                  <div
                    className="product-image"
                    onClick={() => setSelectedProduct(product)}
                  >
                    <SecureImage
                      src={product.image}
                      alt={product.name}
                    />

                    <span className="condition-badge">
                      {product.condition}
                    </span>

                    <button
                      className={
                        favorites.includes(product.id)
                          ? "favorite-btn selected"
                          : "favorite-btn"
                      }
                      onClick={(event) => {
                        event.stopPropagation();
                        toggleFavorite(product.id);
                      }}
                    >
                      <Heart
                        size={18}
                        fill={
                          favorites.includes(product.id)
                            ? "currentColor"
                            : "none"
                        }
                      />
                    </button>
                  </div>

                  <div className="product-info">
                    <span className="product-category">
                      {product.category}
                    </span>

                    <h3>{product.name}</h3>
                    <AvailabilityBadge status={product.availabilityStatus} />

                    <div className="seller">
                      Listed by {product.sellerUsername}
                    </div>

                    <div className="product-bottom">
                      <strong>₹{product.price}</strong>

                      <button
                        onClick={() => setSelectedProduct(product)}
                      >
                        View Item
                        <ArrowRight size={15} />
                      </button>
                    </div>
                  </div>

                </article>
              ))}
            </div>

            {filteredProducts.length === 0 && (
              <div className="empty-state">
                <Search size={32} />

                <h3>No products found</h3>

                <p>
                  Try another search or select a different category.
                </p>

                <button
                  className="primary-btn"
                  onClick={() => {
                    setSearch("");
                    setCategory("All Items");
                  }}
                >
                  Clear filters
                </button>
              </div>
            )}

          </section>

          {/* SELL BANNER */}
          <section className="sell-banner">
            <div>
              <span className="eyebrow">
                HAVE SOMETHING TO SELL?
              </span>

              <h2>
                Turn unused items into
                <br />
                someone else's essentials.
              </h2>

              <p>
                List your books, gadgets, and college supplies in minutes.
              </p>

              <button
                className="primary-btn"
                onClick={() => setPage("sell")}
              >
                Start Selling
                <ArrowRight size={18} />
              </button>
            </div>

            <div className="sell-banner-icon">
              <ShoppingBag size={100} />
            </div>
          </section>
        </>
      )}

      {/* SELL PRODUCT PAGE */}
      {page === "sell" && (
        <section className="form-page">
          <span className="eyebrow">
            JOIN THE CIRCULAR ECONOMY
          </span>

          <h1>List an item for sale</h1>

          <p>
            Give your unused college essentials a second life.
          </p>

          <SellForm
  currentUser={currentUser}
  onProductAdded={() => setPage("home")}
/>
        </section>
      )}

      {/* LOGIN */}
      {page === "login" && (
  <AccountPage
    title="Welcome back!"
    subtitle="Log in using your verified RVCE student email."
    mode="login"
    onSuccess={() => setPage("home")}
    onSwitchPage={() => setPage("signup")}
  />
)}

      {/* SIGNUP */}
      {page === "signup" && (
  <AccountPage
    title="Join Uni-Market"
    subtitle="Create your RVCE student account."
    mode="signup"
    onSuccess={() => setPage("home")}
    onSwitchPage={() => setPage("login")}
  />
)}

      
{/* STUDENT DASHBOARD */}

{page === "dashboard" && currentUser && (

  <SellerDashboard
    key={currentUser.uid}
    currentUser={currentUser}
    favorites={favorites}
    onSell={() => setPage("sell")}
  />

)}


{/* ACCOUNT SECURITY */}

{page === "security" && currentUser?.emailVerified && (
  <AccountSecurity
    key={currentUser.uid}
    onBack={() => setPage("dashboard")}
  />
)}

{/* ADMIN DASHBOARD */}

{page === "admin" && isAdmin && currentUser && (

  <AdminDashboard
    key={currentUser.uid}
    currentUser={currentUser}
    onProductsUpdated={() => {}}
  />

)}


      {/* PRODUCT DETAILS MODAL */}
      
{selectedProduct && (
  <div
    className="modal-overlay"
    onClick={() => setSelectedProduct(null)}
  >
    <div
      className="product-modal"
      onClick={(event) => event.stopPropagation()}
    >
      <button
        className="modal-close"
        onClick={() => setSelectedProduct(null)}
      >
        <X />
      </button>

      <SecureImage
        src={selectedProduct.image}
        alt={selectedProduct.name}
      />

      <div className="modal-info">
        <span className="eyebrow">
          {selectedProduct.category}
        </span>

        <h2>{selectedProduct.name}</h2>
        <AvailabilityBadge status={selectedProduct.availabilityStatus} />

        <strong className="modal-price">
          ₹{selectedProduct.price}
        </strong>

        <div className="product-detail-section">
          <h3>Product Information</h3>

          <p>
            <strong>Category:</strong>{" "}
            {selectedProduct.category}
          </p>

          <p>
            <strong>Condition:</strong>{" "}
            {selectedProduct.condition}
          </p>

          <p>
            <strong>Description:</strong>
          </p>

          <p className="product-description">
            {selectedProduct.description ||
              "No description provided."}
          </p>
        </div>

        <div className="product-detail-section">
          <h3>Seller Information</h3>

          <p>
            <strong>Seller:</strong>{" "}
            {selectedProduct.sellerUsername || "RVCE Student"}
          </p>

          <p>Verified RVCE marketplace listing</p>
        </div>

        {(hardwareMode || lockerEnabled) ? (
          <LockerControls
            product={selectedProduct}
            currentUser={currentUser}
            role="BUYER"
          />
        ) : (
          <PurchasePanel
            key={selectedProduct.id}
            product={selectedProduct}
            currentUser={currentUser}
          />
        )}

        <small className="demo-note">
          Seller contact details remain private.
        </small>
      </div>
    </div>
  </div>
)}


      {/* FOOTER */}
      <footer className="footer">
        <a
          className="brand footer-brand"
          href="#"
          onClick={() => setPage("home")}
        >
          <span className="brand-icon">
            <Recycle size={22} />
          </span>

          <span>
            Uni<span className="brand-highlight">Market</span>
          </span>
        </a>

        <p>
          Campus essentials. Second chances. A sustainable tomorrow.
        </p>

        <span>
          © 2026 Uni-Market · Student marketplace demo
        </span>
      </footer>

    </div>
  );
}

// SELL FORM

function SellForm({ currentUser, onProductAdded }) {
  const [form, setForm] = useState({
    name: "",
    category: "Books",
    price: "",
    condition: "Good",
    description: ""
  });

  const [imageFile, setImageFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [verificationResult, setVerificationResult] = useState(null);
  const [submissionStage, setSubmissionStage] = useState("");

  function update(field, value) {
  setVerificationResult(null);
  setError("");

  setForm((previous) => ({
    ...previous,
    [field]: value
  }));
}

  function handleImage(event) {
    setVerificationResult(null);
    const file = event.target.files?.[0];

    if (!file) return;

    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Please select a JPG, PNG or WEBP image.");
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setError("Image must be smaller than 5 MB.");
      return;
    }

    setError("");
    setImageFile(file);
    setPreview(URL.createObjectURL(file));
  }

  

async function submit(event) {
  event.preventDefault();

  if (submitting) return;

  setError("");
  setVerificationResult(null);

  // Validate student authentication
  if (!currentUser || !currentUser.emailVerified) {
    setError(
      "Please log in using your verified RVCE account."
    );
    return;
  }

  // Validate uploaded image
  if (!imageFile) {
    setError("Please upload a product image.");
    return;
  }

  // Validate product information
  if (!form.name.trim() || !form.description.trim()) {
    setError("Please complete all product details.");
    return;
  }

  const price = Number(form.price);

  if (!Number.isSafeInteger(price) || price <= 0) {
    setError("Please enter a valid whole-number price.");
    return;
  }

  try {
    setSubmitting(true);

    setSubmissionStage(
      "Uploading and verifying your product..."
    );

    // Secure backend submission
    const result = await submitProduct(
      form,
      imageFile,
      currentUser
    );

    setVerificationResult(result.verification);

    // AI rejected the product
    if (result.status === "REJECTED") {
      setError(
        result.message || "Product verification failed."
      );
      return;
    }

    // Product requires admin approval
    if (result.status === "PENDING_REVIEW") {
      alert(
        "Your product has been submitted for manual verification. It will appear on the marketplace only after approval."
      );

      await onProductAdded();
      return;
    }

    // Product successfully approved and published
    if (result.status === "APPROVED") {
      alert(
        "Product verified and listed successfully!"
      );

      await onProductAdded();
      return;
    }

    throw new Error("Unexpected submission response.");

  } catch (err) {
    console.error("Product submission error:", err);

    setError(
      err.message || "Could not submit the product."
    );

  } finally {
    setSubmitting(false);
    setSubmissionStage("");
  }
}



  return (
    <form className="sell-form" onSubmit={submit}>

      <label>
        Product name

        <input
          required
          disabled={submitting}
          value={form.name}
          onChange={(e) => update("name", e.target.value)}
          placeholder="e.g. Scientific Calculator"
        />
      </label>

      <label>
        Category

        <select
          value={form.category}
          onChange={(e) => update("category", e.target.value)}
        >
          <option>Books</option>
          <option>Electronics</option>
          <option>Lab Equipment</option>
          <option>Stationery</option>
          <option>Accessories</option>
        </select>
      </label>

      <label>
        Expected price (₹)

        <input
          required
          type="number"
          min="1"
          step="1"
          value={form.price}
          onChange={(e) => update("price", e.target.value)}
          placeholder="Enter price"
        />
      </label>

      <label>
        Product condition

        <select
          value={form.condition}
          onChange={(e) => update("condition", e.target.value)}
        >
          <option>New</option>
          <option>Like New</option>
          <option>Very Good</option>
          <option>Good</option>
          <option>Fair</option>
        </select>
      </label>

      <label>
        Product description

        <textarea
          required
          value={form.description}
          onChange={(e) => update("description", e.target.value)}
          placeholder="Describe your item..."
          rows="4"
        />
      </label>

      <label className="upload-area">
        <Plus size={25} />

        <strong>Upload product image</strong>

        <span>Choose an image from your computer</span>

        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={handleImage}
          required
        />
      </label>

      {preview && (
        <img
          className="upload-preview"
          src={preview}
          alt="Product preview"
        />
      )}

      {error && (
        <p className="error-message">
          {error}
        </p>
      )}

{submitting && (
  <div className="verification-loading">
    <strong>{submissionStage}</strong>

    <p>
      Please wait while we verify your product.
    </p>
  </div>
)}

{verificationResult && (
  <div
    className={`verification-result ${
      verificationResult.final_decision.toLowerCase()
    }`}
  >
    <h3>AI Verification Report</h3>

    <p>
      <strong>Decision:</strong>{" "}
      {verificationResult.final_decision.replaceAll("_", " ")}
    </p>

    <p>
      <strong>Detected product:</strong>{" "}
      {verificationResult.predicted_product || "Unknown"}
    </p>

    <p>
      <strong>Detected category:</strong>{" "}
      {verificationResult.predicted_category || "Unknown"}
    </p>

    <p>
      <strong>Image quality:</strong>{" "}
      {verificationResult.image_quality?.status || "Not checked"}
    </p>

    <p>
      <strong>Historical duplicate:</strong>{" "}
      {verificationResult.duplicate_report
        ? verificationResult.duplicate_report.duplicate_found
          ? "Possible duplicate detected"
          : "No duplicate found"
        : "Not checked"}
    </p>

    <p>
      <strong>Product condition:</strong>{" "}
      {verificationResult.condition_report?.predicted_condition ||
        "Not checked"}
    </p>

    {verificationResult.issues?.length > 0 && (
      <div>
        <strong>Verification issues:</strong>

        <ul>
          {verificationResult.issues.map((issue) => (
            <li key={issue}>
              {issue.replaceAll("_", " ")}
            </li>
          ))}
        </ul>
      </div>
    )}

    <p>{verificationResult.message}</p>

    <small>
      Approved products are automatically published. Products requiring additional verification are reviewed by an administrator before publication.
    </small>
  </div>
)}


      <button
        className="primary-btn submit-btn"
        type="submit"
        disabled={submitting}
      >
        {submitting
          ? submissionStage || "Processing..."
          : "Submit Product for Verification"}
        <ArrowRight size={18} />
      </button>

      <p className="demo-note">
        Your product image will undergo AI verification
        before publication.
      </p>

    </form>
  );
}



// LOGIN AND SIGNUP
function AccountPage({
  title,
  subtitle,
  mode,
  onSuccess,
  onSwitchPage
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [resetMode, setResetMode] = useState(false);
  async function handlePasswordReset(event) {
    event.preventDefault();

    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await resetStudentPassword(email);

      setMessage(result);
      setPassword("");

    } catch (err) {

      if (err.code === "auth/too-many-requests") {
        setError(
          "Too many requests. Please try again later."
        );
      } else if (err.code === "auth/network-request-failed") {
        setError(
          "Network error. Please check your internet connection."
        );
      } else if (err.code === "auth/invalid-email") {
        setError("Please enter a valid email address.");
      } else {
        setError(err.message || "Unable to send reset email.");
      }

    } finally {
      setLoading(false);
    }
  }

  function switchResetMode(enabled) {
    setResetMode(enabled);
    setError("");
    setMessage("");
    setPassword("");
  }
  async function handleSubmit(event) {
    event.preventDefault();

    setError("");
    setMessage("");
    setLoading(true);

    try {
      if (mode === "signup") {
        if (!fullName.trim()) {
          throw new Error("Please enter your full name.");
        }

        const result = await registerStudent(email, password);

        setMessage(result);
        setPassword("");
      } else {
        await loginStudent(email, password);

        setMessage("Login successful!");

        onSuccess();
      }
    } catch (err) {
      let errorMessage = err.message;

      if (err.code === "auth/email-already-in-use") {
        errorMessage = "This email is already registered. Please log in.";
      } else if (err.code === "auth/invalid-email") {
        errorMessage = "Please enter a valid email address.";
      } else if (err.code === "auth/weak-password") {
        errorMessage = "Password must contain at least 6 characters.";
      } else if (err.code === "auth/invalid-credential") {
        errorMessage = "Incorrect email or password.";
      } else if (err.code === "auth/too-many-requests") {
        errorMessage = "Too many attempts. Please try again later.";
      }

      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  }


  return (
    <section className="form-page">

      <span className="eyebrow">
        RVCE STUDENT-ONLY MARKETPLACE
      </span>

      <h1>
        {resetMode ? "Reset Password" : title}
      </h1>

      <p>
        {resetMode
          ? "Enter your registered RVCE email to receive a secure password reset link."
          : subtitle}
      </p>

      <form
        className="sell-form"
        onSubmit={
          resetMode
            ? handlePasswordReset
            : handleSubmit
        }
      >

        {mode === "signup" && !resetMode && (
          <label>
            Full name

            <input
              required
              value={fullName}
              onChange={(e) =>
                setFullName(e.target.value)
              }
              placeholder="Your full name"
            />
          </label>
        )}

        <label>
          RVCE College Email

          <input
            required
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) =>
              setEmail(e.target.value)
            }
            placeholder="you@rvce.edu.in"
          />

          <small>
            Only @rvce.edu.in email addresses
            are accepted.
          </small>
        </label>

        {!resetMode && (
          <label>
            Password

            <input
              required
              type="password"
              minLength="6"
              autoComplete={
                mode === "signup"
                  ? "new-password"
                  : "current-password"
              }
              value={password}
              onChange={(e) =>
                setPassword(e.target.value)
              }
              placeholder="Enter your password"
            />
          </label>
        )}

        {mode === "login" && !resetMode && (
          <div style={{ textAlign: "right" }}>

            <button
              type="button"
              disabled={loading}
              onClick={() => switchResetMode(true)}
              style={{
                border: "none",
                background: "none",
                color: "#15803d",
                fontWeight: "600",
                cursor: "pointer",
                fontSize: "14px"
              }}
            >
              Forgot Password?
            </button>

          </div>
        )}

        {error && (
          <div
            role="alert"
            style={{
              padding: "12px",
              background: "#fee2e2",
              color: "#991b1b",
              borderRadius: "8px",
              fontSize: "14px"
            }}
          >
            {error}
          </div>
        )}

        {message && (
          <div
            role="status"
            style={{
              padding: "12px",
              background: "#dcfce7",
              color: "#166534",
              borderRadius: "8px",
              fontSize: "14px"
            }}
          >
            {message}
          </div>
        )}

        <button
          className="primary-btn submit-btn"
          type="submit"
          disabled={loading}
        >
          {loading
            ? "Please wait..."
            : resetMode
              ? "Send Password Reset Link"
              : mode === "signup"
                ? "Create Account"
                : "Log In"}

          {!loading && <ArrowRight size={18} />}
        </button>

        <p className="demo-note">
          {resetMode
            ? "Password reset is securely handled by Firebase Authentication."
            : "Registration and login are powered by Firebase Authentication."}
        </p>

        <p style={{ textAlign: "center" }}>

          {!resetMode && (
            <>
              {mode === "signup"
                ? "Already have an account?"
                : "New to Uni-Market?"}

              {" "}
            </>
          )}

          <button
            type="button"
            disabled={loading}
            onClick={
              resetMode
                ? () => switchResetMode(false)
                : onSwitchPage
            }
            style={{
              border: "none",
              background: "none",
              color: "#15803d",
              fontWeight: "600",
              cursor: "pointer"
            }}
          >
            {resetMode
              ? "Back to Login"
              : mode === "signup"
                ? "Log In"
                : "Sign Up"}
          </button>

        </p>

      </form>

    </section>
  );
}


function AccountSecurity({ onBack }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function handleChangePassword(event) {
    event.preventDefault();

    if (loading) return;

    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await changeStudentPassword(
        currentPassword
      );

      setMessage(result);

    } catch (err) {
      if (
        err.code === "auth/invalid-credential" ||
        err.code === "auth/wrong-password"
      ) {
        setError("Incorrect current password.");
      } else if (err.code === "auth/too-many-requests") {
        setError(
          "Too many attempts. Please try again later."
        );
      } else if (err.code === "auth/network-request-failed") {
        setError(
          "Network error. Please check your connection."
        );
      } else {
        setError(
          "Unable to send password change link. Please try again."
        );
      }
    } finally {
      setCurrentPassword("");
      setLoading(false);
    }
  }

  return (
    <section className="form-page">

      <span className="eyebrow">
        ACCOUNT SECURITY
      </span>

      <h1>Change Password</h1>

      <p>
        Secure your Uni-Market account using your
        registered RVCE email.
      </p>

      <form
        className="sell-form"
        onSubmit={handleChangePassword}
      >

        <div style={{
          display: "flex",
          alignItems: "center",
          gap: "10px",
          color: "#15803d"
        }}>
          <ShieldCheck size={24} />
          <strong>Verified RVCE Account</strong>
        </div>

        <label>
          Current Password

          <input
            required
            type="password"
            autoComplete="current-password"
            value={currentPassword}
            disabled={loading}
            onChange={(event) =>
              setCurrentPassword(event.target.value)
            }
            placeholder="Enter your current password"
          />
        </label>

        {error && (
          <div
            role="alert"
            style={{
              padding: "12px",
              background: "#fee2e2",
              color: "#991b1b",
              borderRadius: "8px"
            }}
          >
            {error}
          </div>
        )}

        {message && (
          <div
            role="status"
            style={{
              padding: "12px",
              background: "#dcfce7",
              color: "#166534",
              borderRadius: "8px"
            }}
          >
            {message}
          </div>
        )}

        <button
          className="primary-btn submit-btn"
          type="submit"
          disabled={loading}
        >
          {loading
            ? "Sending secure link..."
            : "Send Password Change Link"}

          {!loading && <ArrowRight size={18} />}
        </button>

        <p className="demo-note">
          Your password will only change after you
          complete the process using the link sent
          to your registered email.
        </p>

        <button
          type="button"
          className="secondary-btn"
          disabled={loading}
          onClick={onBack}
        >
          Back to Dashboard
        </button>

      </form>

    </section>
  );
}


export default App;
