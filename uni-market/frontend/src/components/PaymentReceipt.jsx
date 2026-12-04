import { Download, X, FileText } from "lucide-react";

export default function PaymentReceipt({
  receipt,
  onClose
}) {

  if (!receipt) return null;

  const amount = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR"
  }).format(receipt.amount / 100);

  const date = receipt.createdAt
    ? new Date(receipt.createdAt).toLocaleString(
        "en-IN",
        { timeZone: "Asia/Kolkata" }
      )
    : "Unavailable";

  const details = [
    ["Receipt Number", receipt.receiptNumber],
    ["Product", receipt.productName],
    ["Buyer", receipt.buyerUsername],
    ["Seller", receipt.sellerUsername],
    ["Amount", amount],
    ["Payment Status", receipt.paymentStatus],
    ["Payment Gateway", receipt.gateway],
    ["Payment ID", receipt.paymentId],
    ["Gateway Order", receipt.gatewayOrder],
    ["Recorded At (IST)", date]
  ];

  function downloadReceipt() {

    const content = [
      "UNI-MARKET",
      "TEST PAYMENT RECEIPT",
      "================================",
      "",
      ...details.map(
        ([label, value]) =>
          `${label}: ${value ?? "N/A"}`
      ),
      "",
      "================================",
      "Razorpay Test Mode.",
      "No real money was transferred.",
      "This is not a tax invoice."
    ].join("\n");

    const blob = new Blob(
      [content],
      { type: "text/plain;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download =
      `UniMarket-Receipt-${receipt.receiptNumber}.txt`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(
      () => URL.revokeObjectURL(url),
      1000
    );
  }

  return (

    <div className="transaction-receipt">

      <div className="management-heading">

        <h2>
          <FileText size={22} />
          {" "}Payment Receipt
        </h2>

        <button
          className="management-button"
          onClick={onClose}
          aria-label="Close receipt"
        >
          <X size={18} />
        </button>

      </div>

      <div className="receipt-brand">

        <h2>UniMarket</h2>

        <p>TEST PAYMENT RECEIPT</p>

        <h1>{amount}</h1>

        <span className="management-status APPROVED">
          PAYMENT CAPTURED
        </span>

      </div>

      {details.map(([label, value]) => (

        <div className="receipt-row" key={label}>

          <span>{label}</span>

          <strong>{value ?? "N/A"}</strong>

        </div>

      ))}

      <div className="checkout-warning">

        Razorpay Test Mode — no real money
        was transferred. This is not a tax invoice.

      </div>

      <button
        className="management-button"
        onClick={downloadReceipt}
      >
        <Download size={18} />
        Download Receipt
      </button>

    </div>

  );

}