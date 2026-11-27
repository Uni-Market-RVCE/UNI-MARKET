
import { initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBlD6mEqbDRfnVy2R0sS3rj6g_qJo-Y0zM",
  authDomain: "uni-market-465b7.firebaseapp.com",
  projectId: "uni-market-465b7",
  storageBucket: "uni-market-465b7.firebasestorage.app",
  messagingSenderId: "19336040919",
  appId: "1:19336040919:web:5723fb37623c943185fb92"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);

// Initialize Firebase Authentication
export const auth = getAuth(app);

// Initialize Cloud Firestore
export const db = getFirestore(app);

export default app;
