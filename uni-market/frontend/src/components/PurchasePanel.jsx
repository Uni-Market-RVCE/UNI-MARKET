import { API_BASE_URL } from "../config";
import {
  useState,
  useEffect,
  useCallback,
  useRef
} from "react";

import {
  Clock,
  CreditCard,
  CheckCircle,
  AlertTriangle,
  RefreshCw
} from "lucide-react";

import { auth, hardwareMode } from "../firebase";


let sdk;

function loadSdk() {

  if (window.Razorpay) {
    return Promise.resolve();
  }

  if (!sdk) {

    sdk = new Promise((resolve, reject) => {

      const script = document.createElement("script");

      script.src =
        "https://checkout.razorpay.com/v1/checkout.js";

      script.onload = resolve;

      script.onerror = () => {
        sdk = null;
        script.remove();

        reject(
          new Error("Checkout SDK unavailable.")
        );
      };

      document.head.appendChild(script);

    });

  }

  return sdk;
}


function formatTime(seconds) {

  const minutes = Math.floor(seconds / 60);
  const remaining = seconds % 60;

  return (
    String(minutes).padStart(2, "0") +
    ":" +
    String(remaining).padStart(2, "0")
  );
}


export default function PurchasePanel(props) {

  if (hardwareMode) return null;

  return (
    <PurchasePanelContent
      key={`${props.product.id}:${props.currentUser?.uid || "guest"}`}
      {...props}
    />
  );
}


function PurchasePanelContent({
  product,
  currentUser,
  inspectionId = null,
  requireInspection = false
}) {

  const [busy, setBusy] = useState(false);
  const [present, setPresent] = useState(false);
  const [message, setMessage] = useState("");
  const [session, setSession] = useState(null);
  const [remaining, setRemaining] = useState(null);
  const [deadline, setDeadline] = useState(null);

  const [statusLoading, setStatusLoading] =
    useState(false);

  const [statusError, setStatusError] =
    useState("");

  const popupOpen = useRef(false);
  const actionBusy = useRef(false);
  const checking = useRef(false);
  const checkoutRef = useRef(null);
  const mounted = useRef(true);

  const productId = product.id;
  const userId = currentUser?.uid;

  const ownListing =
    product.sellerId === userId;


  const request = useCallback(
    async (action, body) => {

      if (
        !auth.currentUser ||
        auth.currentUser.uid !== userId
      ) {
        throw new Error("Please sign in again.");
      }

      const token =
        await auth.currentUser.getIdToken();

      const response = await fetch(
        `${API_BASE_URL}/checkout/${encodeURIComponent(productId)}/${action}`,
        {
          method: body ? "POST" : "GET",

          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json"
          },

          ...(body
            ? { body: JSON.stringify(body) }
            : {})
        }
      );

      const data = await response.json();

      if (!response.ok) {

        const error = new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Checkout request failed."
        );

        error.status = response.status;

        throw error;
      }

      return data;

    },
    [productId, userId]
  );


  const applySession = useCallback(data => {

    if (!mounted.current) return;

    setSession(data);

    if (
      data.state === "PAID" ||
      data.state === "CLOSED"
    ) {

      setDeadline(null);
      setRemaining(null);

      return;
    }

    if (
      typeof data.remainingSeconds === "number"
    ) {

      const seconds = Math.max(
        0,
        data.remainingSeconds
      );

      setRemaining(seconds);

      setDeadline(
        performance.now() + seconds * 1000
      );

    } else {

      setRemaining(null);
      setDeadline(null);

    }

  }, []);


  const checkStatus = useCallback(
    async (silent = false) => {

      if (
        !userId ||
        ownListing ||
        checking.current ||
        popupOpen.current ||
        actionBusy.current
      ) return;

      checking.current = true;

      if (!silent) {
        setStatusLoading(true);
      }

      try {

        const result = await request("status");

        if (!mounted.current) return;

        applySession(result);
        setStatusError("");

        if (result.state === "PAID") {

          setMessage(
            "Test payment confirmed successfully!"
          );

        } else if (
          result.state === "PROCESSING"
        ) {

          setMessage(
            "Payment is awaiting confirmation."
          );

        } else if (
          result.state === "REVIEW_REQUIRED"
        ) {

          setMessage(
            "Checkout requires reconciliation. " +
            "The product remains protected."
          );

        } else if (
          result.state === "OPEN" &&
          result.lastPaymentStatus === "FAILED"
        ) {

          setMessage(
            "Payment failed. Retry within " +
            "the original checkout window."
          );

        } else if (result.state === "OPEN") {

          setMessage(
            "Your checkout is active."
          );

        } else if (result.state === "CLOSED") {

          setMessage("Checkout is closed.");

        }

      } catch (error) {

        if (!mounted.current) return;

        if (error.status === 404) {

          setSession(null);
          setRemaining(null);
          setDeadline(null);
          setStatusError("");

          if (!silent) {
            setMessage(
              "No checkout found for your account."
            );
          }

        } else {

          setStatusError(error.message);

        }

      } finally {

        checking.current = false;

        if (mounted.current) {
          setStatusLoading(false);
        }

      }

    },
    [
      userId,
      ownListing,
      request,
      applySession
    ]
  );


  // Component lifecycle

  useEffect(() => {

    mounted.current = true;

    return () => {

      mounted.current = false;

      if (checkoutRef.current) {

        try {
          checkoutRef.current.close();
        } catch {
          // Checkout may already be closed.
        }

      }

    };

  }, []);


  // Recover existing checkout and poll payment status

  useEffect(() => {

    if (
      !userId ||
      ownListing ||
      session?.state === "PAID"
    ) return;

    const shouldPoll =
      product.availabilityStatus !== "AVAILABLE" ||
      (
        session !== null &&
        session.state !== "CLOSED"
      );

    if (!shouldPoll) return;

    checkStatus(true);

    const interval = setInterval(() => {

      checkStatus(true);

    }, 10000);

    return () => clearInterval(interval);

  }, [
    userId,
    ownListing,
    product.availabilityStatus,
    session?.state,
    checkStatus
  ]);


  // Live countdown

  useEffect(() => {

    if (deadline === null) return;

    function updateTimer() {

      const seconds = Math.max(
        0,
        Math.ceil(
          (deadline - performance.now()) / 1000
        )
      );

      setRemaining(seconds);

    }

    updateTimer();

    const interval = setInterval(
      updateTimer,
      1000
    );

    return () => clearInterval(interval);

  }, [deadline]);


  // Close expired checkout popup

  useEffect(() => {

    if (
      remaining !== 0 ||
      session?.state !== "OPEN"
    ) return;

    if (
      popupOpen.current &&
      checkoutRef.current
    ) {

      try {
        checkoutRef.current.close();
      } catch {
        // Checkout may already be closed.
      }

    }

    checkStatus(true);

  }, [
    remaining,
    session?.state,
    checkStatus
  ]);


  async function buy() {

    if (hardwareMode ||
        (requireInspection && !inspectionId)) {
      setMessage("Confirmed inspection required.");
      return;
    }

    if (
      actionBusy.current ||
      checking.current ||
      !present ||
      !userId
    ) return;

    actionBusy.current = true;

    setBusy(true);
    setMessage("");
    setStatusError("");

    try {

      await loadSdk();

      const data = await request(
        "start",
        {
          at_locker: present,
          ...(inspectionId
            ? { inspection_id: inspectionId }
            : {})
        }
      );

      if (!mounted.current) return;

      applySession({
        ...data,
        canRetry: true
      });

      const seconds = data.remainingSeconds;

      if (
        !Number.isFinite(seconds) ||
        seconds <= 0
      ) {

        throw new Error(
          "Checkout expired. Check payment status."
        );

      }

      const checkout = new window.Razorpay({

        key: data.key,
        order_id: data.orderId,
        amount: data.amount,
        currency: "INR",

        name: "Uni-Market — TEST MODE",
        description: product.name,

        timeout: seconds,

        handler: async proof => {

          popupOpen.current = false;

          try {

            const result = await request(
              "verify",
              proof
            );

            applySession(result);

            if (mounted.current) {

              setMessage(
                "Test payment confirmed successfully!"
              );

            }

          } catch (error) {

            if (mounted.current) {

              setMessage(
                error.message +
                " Check your payment status."
              );

            }

          } finally {

            actionBusy.current = false;

            if (mounted.current) {

              setBusy(false);
              checkStatus(true);

            }

          }

        },

        modal: {

          ondismiss: () => {

            popupOpen.current = false;
            actionBusy.current = false;

            if (!mounted.current) return;

            setBusy(false);

            setMessage(
              "Checkout closed. Your original " +
              "15-minute timer continues."
            );

            checkStatus(true);

          }

        }

      });


      checkout.on("payment.failed", () => {

        if (!mounted.current) return;

        setMessage(
          "Payment failed. Retry within " +
          "the original checkout window."
        );

      });

      checkoutRef.current = checkout;
      popupOpen.current = true;

      checkout.open();

    } catch (error) {

      popupOpen.current = false;
      actionBusy.current = false;

      if (mounted.current) {

        setMessage(error.message);
        setBusy(false);

        checkStatus(true);

      }

    }

  }


  const paid = session?.state === "PAID";

  const expired =
    remaining === 0 ||
    session?.expired === true;

  const processing =
    session?.state === "PROCESSING";

  const reviewRequired =
    session?.state === "REVIEW_REQUIRED";

  const activeCheckout =
    session?.state === "OPEN" &&
    !expired &&
    session?.canRetry === true;

  const available =
    product.availabilityStatus === "AVAILABLE";

  const canBuy =
    !hardwareMode &&
    (!requireInspection || Boolean(inspectionId)) &&
    !paid &&
    !expired &&
    !processing &&
    !reviewRequired &&
    !statusError &&
    (
      activeCheckout ||
      (
        available &&
        (
          !session ||
          session.state === "CLOSED"
        )
      )
    );


  if (ownListing) {

    return (
      <div className="availability-notice">
        This is your own listing.
      </div>
    );

  }


  return (

    <div className="availability-notice">

      <strong>
        <CreditCard size={18} />
        {" "}Test Mode — no real money
      </strong>


      {paid ? (

        <div className="checkout-success">

          <CheckCircle size={32} />

          <h3>Payment Successful</h3>

          <p>
            Your test payment has been verified.
          </p>

        </div>

      ) : (

        <>

          <p>
            Collection: 8 AM–6 PM IST.
            Checkout window: 15 minutes.
          </p>


          {remaining !== null && (

            <div className="checkout-timer">

              <div className="checkout-timer-label">

                <Clock size={18} />

                {expired
                  ? "Checkout expired"
                  : "Time remaining"}

              </div>

              <div
                className={
                  remaining <= 120
                    ? "checkout-time urgent"
                    : "checkout-time"
                }
              >
                {formatTime(remaining)}
              </div>

              <div className="checkout-progress">

                <div
                  className="checkout-progress-fill"
                  style={{
                    width: `${Math.min(
                      100,
                      remaining / 900 * 100
                    )}%`
                  }}
                />

              </div>

              <small>
                Closing the payment popup
                does not reset your timer.
              </small>

            </div>

          )}


          {(expired || reviewRequired) && (

            <div className="checkout-warning">

              <AlertTriangle size={18} />

              <p>
                {expired
                  ? "Your checkout window has ended."
                  : "Checkout requires reconciliation."}
                {" "}The reservation remains locked
                until payment status is resolved.

              </p>

            </div>

          )}


          {processing && (

            <p className="checkout-warning">
              Payment awaiting confirmation.
              Please do not pay again.
            </p>

          )}


          {!available && !session && userId && (

            <p>
              This product is currently unavailable
              for a new checkout.
            </p>

          )}


          {canBuy && (

            <>

              <label>

                <input
                  type="checkbox"
                  checked={present}
                  disabled={busy}
                  onChange={event =>
                    setPresent(event.target.checked)
                  }
                />

                {" "}I am at the collection locker.

              </label>


              <button
                className="primary-btn checkout-button"
                disabled={
                  busy ||
                  statusLoading ||
                  !present ||
                  !userId
                }
                onClick={buy}
              >

                {busy
                  ? "Processing..."
                  : activeCheckout
                    ? "Resume My Checkout"
                    : "Buy Now (Test)"}

              </button>

            </>

          )}


          {userId &&
            (!available || session) && (

              <button
                className="primary-btn checkout-status-button"
                disabled={busy || statusLoading}
                onClick={() => checkStatus()}
              >

                <RefreshCw size={16} />

                {" "}

                {statusLoading
                  ? "Checking..."
                  : "Check My Payment Status"}

              </button>

            )}

        </>

      )}


      {statusError && (

        <p className="checkout-warning">
          {statusError}
        </p>

      )}


      {message && (

        <p role="status">
          {message}
        </p>

      )}

    </div>

  );

}