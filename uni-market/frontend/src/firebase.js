
import { initializeApp } from "firebase/app";
import { getAuth, connectAuthEmulator } from "firebase/auth";
import { getFirestore, connectFirestoreEmulator } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBlD6mEqbDRfnVy2R0sS3rj6g_qJo-Y0zM",
  authDomain: "uni-market-465b7.firebaseapp.com",
  projectId: "uni-market-465b7",
  storageBucket: "uni-market-465b7.firebasestorage.app",
  messagingSenderId: "19336040919",
  appId: "1:19336040919:web:5723fb37623c943185fb92"
};

// Initialize Firebase
export const hardwareMode =
  import.meta.env.MODE === "hardware";

const emulatorEnabled =
  import.meta.env.VITE_USE_FIREBASE_EMULATOR === "true";

if (hardwareMode !== emulatorEnabled) {
  throw new Error("Unsafe Firebase environment configuration.");
}

if (
  hardwareMode &&
  import.meta.env.VITE_FIREBASE_PROJECT_ID !==
    "demo-uni-market-hardware"
) {
  throw new Error("Invalid hardware development project.");
}

const app = initializeApp(
  hardwareMode
    ? {
        apiKey: "demo-api-key",
        projectId: "demo-uni-market-hardware",
        authDomain: "demo-uni-market-hardware.firebaseapp.com",
        appId: "demo-uni-market-hardware"
      }
    : firebaseConfig
);

// Initialize Firebase Authentication
export const auth = getAuth(app);

// Initialize Cloud Firestore
export const db = getFirestore(app);

if (hardwareMode) {
  connectAuthEmulator(
    auth,
    "http://127.0.0.1:9099"
  );

  connectFirestoreEmulator(
    db,
    "127.0.0.1",
    8080
  );

  console.info("UNI-MARKET: Hardware development mode");
}

export default app;
