import {
  useEffect,
  useState,
  useCallback
} from "react";

import {
  ShoppingBag,
  Wallet,
  IndianRupee,
  RefreshCw,
  FileText
} from "lucide-react";

import {
  getMyPurchases,
  getMySales,
  getPaymentReceipt
} from "../api";

import PaymentReceipt from "./PaymentReceipt";


function formatAmount(amount) {

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR"
  }).format(amount / 100);

}


export default function TransactionHistory({
  currentUser,
  mode = "purchases"
}) {

  return (
    <TransactionHistoryContent
      key={`${currentUser?.uid}:${mode}`}
      currentUser={currentUser}
      mode={mode}
    />
  );

}


function TransactionHistoryContent({
  currentUser,
  mode
}) {

  const isPurchase = mode === "purchases";

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState(null);

  const [receiptLoading, setReceiptLoading] =
    useState(null);


  const loadTransactions = useCallback(async () => {

    if (!currentUser) return;

    setLoading(true);
    setError("");
    setReceipt(null);

    try {

      const result = isPurchase
        ? await getMyPurchases(currentUser)
        : await getMySales(currentUser);

      setData(result);

    } catch (err) {

      setError(err.message);

    } finally {

      setLoading(false);

    }

  }, [currentUser, isPurchase]);


  useEffect(() => {

    loadTransactions();

  }, [loadTransactions]);


  async function viewReceipt(orderId) {

    setReceiptLoading(orderId);
    setError("");
    setReceipt(null);

    try {

      const result = await getPaymentReceipt(
        currentUser,
        orderId
      );

      setReceipt(result);

    } catch (err) {

      setError(err.message);

    } finally {

      setReceiptLoading(null);

    }

  }


  const orders = data?.orders || [];

  const Icon = isPurchase
    ? ShoppingBag
    : Wallet;


  return (

    <div className="transaction-history">

      <div className="management-heading">

        <div>

          <h2>
            {isPurchase
              ? "My Purchases"
              : "My Sales"}
          </h2>

          <p>
            Completed Razorpay Test Mode transactions.
          </p>

        </div>

        <button
          className="management-button"
          onClick={loadTransactions}
          disabled={loading || receiptLoading !== null}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </div>


      <div className="management-stats">

        <div className="management-stat">

          <Icon size={24} color="#15803d" />

          <p>
            {isPurchase
              ? "Completed Purchases"
              : "Completed Sales"}
          </p>

          <h2>{data?.total ?? "—"}</h2>

        </div>

        <div className="management-stat">

          <IndianRupee size={24} color="#15803d" />

          <p>
            {isPurchase
              ? "Total Test Spending"
              : "Total Test Sale Value"}
          </p>

          <h2>
            {data
              ? formatAmount(data.totalAmount)
              : "—"}
          </h2>

        </div>

      </div>


      {error && (

        <div className="management-error">
          {error}
        </div>

      )}


      {loading ? (

        <p>Loading transactions...</p>

      ) : !data ? (

        <p>Transaction history unavailable.</p>

      ) : orders.length === 0 ? (

        <div className="management-empty">

          <Icon size={36} />

          <h3>
            {isPurchase
              ? "No purchases yet"
              : "No sales yet"}
          </h3>

          <p>
            Completed transactions will appear here.
          </p>

        </div>

      ) : (

        <div className="transaction-list">

          {orders.map(order => (

            <article
              className="transaction-card"
              key={order.id}
            >

              <div className="management-heading">

                <div>

                  <h3>{order.productName}</h3>

                  <p>
                    {isPurchase
                      ? `Seller: ${order.sellerUsername}`
                      : `Buyer: ${order.buyerUsername}`}
                  </p>

                </div>

                <span className="management-status APPROVED">
                  PAID
                </span>

              </div>

              <h2>{formatAmount(order.amount)}</h2>

              <p>
                Order reference: {order.id}
              </p>

              <p>
                {order.createdAt
                  ? new Date(
                      order.createdAt
                    ).toLocaleString("en-IN", {
                      timeZone: "Asia/Kolkata"
                    }) + " IST"
                  : "Date unavailable"}
              </p>

              <button
                className="management-button"
                onClick={() => viewReceipt(order.id)}
                disabled={receiptLoading !== null}
              >

                <FileText size={16} />

                {receiptLoading === order.id
                  ? "Loading..."
                  : "View Receipt"}

              </button>

              {receipt?.id === order.id && (

                <PaymentReceipt
                  receipt={receipt}
                  onClose={() => setReceipt(null)}
                />

              )}

            </article>

          ))}

        </div>

      )}

    </div>

  );

}