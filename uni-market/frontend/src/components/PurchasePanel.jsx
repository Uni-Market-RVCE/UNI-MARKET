import { useState } from 'react';
import { auth } from '../firebase';
let sdk;
function loadSdk() {
  if (window.Razorpay) return Promise.resolve();
  if (!sdk) sdk = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = resolve;
    script.onerror = () => { sdk = null; script.remove(); reject(new Error('Checkout SDK unavailable')); };
    document.head.appendChild(script);
  });
  return sdk;
}
export default function PurchasePanel({product, currentUser}) {
  const [busy, setBusy] = useState(false);
  const [present, setPresent] = useState(false);
  const [message, setMessage] = useState('');
  async function request(action, body) {
    if (!auth.currentUser || auth.currentUser.uid !== currentUser?.uid) throw new Error('Please sign in again.');
    const token = await auth.currentUser.getIdToken();
    const res = await fetch(`http://localhost:8000/checkout/${encodeURIComponent(product.id)}/${action}`, {method: body ? 'POST' : 'GET', headers: {'Authorization': `Bearer ${token}`, 'Content-Type':'application/json'}, ...(body ? {body:JSON.stringify(body)} : {})});
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Checkout request failed');
    return data;
  }
  async function check() {
    setBusy(true);
    try { const result = await request('status'); setMessage(result.state === 'PAID' ? 'Test payment confirmed!' : result.state === 'REVIEW_REQUIRED' ? 'Checkout needs reconciliation. Product remains locked.' : 'Payment not captured yet.'); }
    catch(e) { setMessage(e.message); } finally { setBusy(false); }
  }
  async function buy() {
    setBusy(true); setMessage('');
    try {
      await loadSdk();
      const data = await request('start', {at_locker:present});
      const remaining = Math.floor((Date.parse(data.expiresAt)-Date.now())/1000);
      if (remaining <= 0) throw new Error('Checkout expired. Check payment status.');
      const checkout = new window.Razorpay({key:data.key, order_id:data.orderId, amount:data.amount, currency:'INR', name:'Uni-Market — TEST MODE', description:product.name, timeout:remaining, handler:async proof => {
        try { await request('verify', proof); setMessage('Test payment confirmed!'); }
        catch(e) { setMessage(e.message + ' Use Check payment status.'); } finally { setBusy(false); }
      }, modal:{ondismiss:()=>{setBusy(false);setMessage('Checkout closed; use Check payment status or resume.');}}});
      checkout.on('payment.failed',()=>setMessage('Payment failed. Retry within the original checkout window.'));
      checkout.open();
    } catch(e) {setMessage(e.message);setBusy(false);}
  }
  if (product.sellerId === currentUser?.uid) return <div className="availability-notice">This is your own listing.</div>;
  return <div className="availability-notice">
    <strong>Test Mode — no real money</strong>
    {['AVAILABLE','PAYMENT_PENDING'].includes(product.availabilityStatus) && <><p>Collection: 8 AM–6 PM IST. Checkout window: 10 minutes.</p><label><input type="checkbox" checked={present} onChange={e=>setPresent(e.target.checked)}/> I am at the collection locker.</label><button className="primary-btn checkout-button" disabled={busy || !present || !currentUser} onClick={buy}>{product.availabilityStatus === 'AVAILABLE' ? 'Buy Now (Test)' : 'Resume my checkout'}</button></>}
    {product.availabilityStatus !== 'AVAILABLE' && <button className="primary-btn" disabled={busy || !currentUser} onClick={check}>Check my payment status</button>}
    {message && <p role="status">{message}</p>}
  </div>;
}
