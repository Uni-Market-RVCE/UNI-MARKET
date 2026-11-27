
import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  sendEmailVerification,
  signOut
} from "firebase/auth";

import {
  doc,
  runTransaction,
  serverTimestamp
} from "firebase/firestore";

import { auth, db } from "./firebase";

// Allow only RVCE email addresses
export function isRvceEmail(email) {
  return /^[^\s@]+@rvce\.edu\.in$/i.test(email.trim());
}

// RVCE, campus and engineering-themed username words
const firstWords = [
  "Green",
  "Swift",
  "Mighty",
  "Electric",
  "Curious",
  "Pixel",
  "Circuit",
  "Campus",
  "Techie",
  "Bold",
  "Cosmic",
  "Clever",
  "Brave",
  "Rapid",
  "Cyber",
  "Scholar",
  "Golden",
  "Silver",
  "Quantum",
  "Robo"
];

const secondWords = [
  "Garuda",
  "Falcon",
  "Maverick",
  "Ninja",
  "Engineer",
  "Crafter",
  "Inventor",
  "Trailblazer",
  "Scholar",
  "Pioneer",
  "Legend",
  "Ranger",
  "Thinker",
  "Coder",
  "Innovator",
  "Explorer",
  "Phoenix",
  "Titan",
  "Voyager",
  "Creator"
];

// Generate a unique permanent username
async function generateUniqueUsername(userId) {
  const combinations = [];

  for (const first of firstWords) {
    for (const second of secondWords) {
      combinations.push(`${first}${second}`);
    }
  }

  // Randomize combinations
  for (let i = combinations.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [combinations[i], combinations[j]] =
      [combinations[j], combinations[i]];
  }

  for (const username of combinations) {
    const usernameKey = username.toLowerCase();

    const usernameRef = doc(db, "usernames", usernameKey);
    const userRef = doc(db, "users", userId);

    const reserved = await runTransaction(db, async (transaction) => {
      const usernameSnapshot = await transaction.get(usernameRef);

      if (usernameSnapshot.exists()) {
        return false;
      }

      transaction.set(usernameRef, {
        uid: userId,
        username: username,
        createdAt: serverTimestamp()
      });

      transaction.set(userRef, {
        username: username,
        createdAt: serverTimestamp()
      });

      return true;
    });

    if (reserved) {
      return username;
    }
  }

  throw new Error(
    "Could not generate a unique username. Please try again."
  );
}

// Register a student
export async function registerStudent(email, password) {
  const normalizedEmail = email.trim().toLowerCase();

  if (!isRvceEmail(normalizedEmail)) {
    throw new Error(
      "Only @rvce.edu.in email addresses are allowed."
    );
  }

  const credential = await createUserWithEmailAndPassword(
    auth,
    normalizedEmail,
    password
  );

  try {
    const username = await generateUniqueUsername(
      credential.user.uid
    );

    await sendEmailVerification(credential.user);
    await signOut(auth);

    return `Your Uni-Market username is ${username}. Verification email sent. Please verify your RVCE email before logging in.`;

  } catch (error) {
    console.error("Username registration error:", error);
    throw error;
  }
}

// Log in a student
export async function loginStudent(email, password) {
  const normalizedEmail = email.trim().toLowerCase();

  if (!isRvceEmail(normalizedEmail)) {
    throw new Error(
      "Access denied. Use your @rvce.edu.in email."
    );
  }

  const credential = await signInWithEmailAndPassword(
    auth,
    normalizedEmail,
    password
  );

  if (!credential.user.emailVerified) {
    await signOut(auth);
    throw new Error(
      "Please verify your email before logging in."
    );
  }

  return credential.user;
}
