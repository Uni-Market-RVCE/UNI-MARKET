
import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  sendEmailVerification,
  signOut,
  sendPasswordResetEmail,
  reauthenticateWithCredential,
  EmailAuthProvider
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
// Request password reset for an RVCE student
export async function resetStudentPassword(email) {

  const normalizedEmail = email.trim().toLowerCase();

  if (!isRvceEmail(normalizedEmail)) {
    throw new Error(
      "Only @rvce.edu.in email addresses are allowed."
    );
  }

  try {

    await sendPasswordResetEmail(
      auth,
      normalizedEmail
    );

  } catch (error) {

    // Avoid revealing whether an account exists
    if (error.code !== "auth/user-not-found") {
      throw error;
    }

  }

  return (
    "If an account exists for this email, " +
    "a password reset link will be sent. " +
    "Please check your inbox and spam folder."
  );
}

// Request password change for a logged-in student
export async function changeStudentPassword(currentPassword) {

  const user = auth.currentUser;

  // Check authentication
  if (!user) {
    throw new Error(
      "Please log in before changing your password."
    );
  }

  // Check RVCE email
  if (!user.email || !isRvceEmail(user.email)) {
    throw new Error(
      "Only RVCE student accounts are allowed."
    );
  }

  // Check email verification
  if (!user.emailVerified) {
    throw new Error(
      "Please verify your email before changing your password."
    );
  }

  // Check current password input
  if (!currentPassword) {
    throw new Error(
      "Please enter your current password."
    );
  }

  // Create authentication credentials
  const credential = EmailAuthProvider.credential(
    user.email,
    currentPassword
  );

  // Confirm the student's identity
  await reauthenticateWithCredential(
    user,
    credential
  );

  // Send secure password reset email
  await sendPasswordResetEmail(
    auth,
    user.email
  );

  return (
    "A password change link has been sent to your " +
    "registered RVCE email. Please check your inbox " +
    "and spam folder."
  );
}