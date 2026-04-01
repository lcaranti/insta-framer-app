import { onAuthStateChanged, signInWithPopup, signOut, type User } from "firebase/auth";
import { auth, googleProvider } from "./firebase.js";

class AuthState {
  user = $state<User | null>(null);
  loading = $state(true);
  error = $state<string | null>(null);

  constructor() {
    // Only run on client
    if (typeof window !== "undefined") {
      onAuthStateChanged(auth, (firebaseUser) => {
        this.user = firebaseUser;
        this.loading = false;
      });
    } else {
      this.loading = false;
    }
  }

  get isAuthenticated() {
    return this.user !== null;
  }

  async loginWithGoogle() {
    this.error = null;
    try {
      await signInWithPopup(auth, googleProvider);
    } catch (err: any) {
      console.error("Login failed", err);
      this.error = err?.message || "Failed to sign in. Please try again.";
    }
  }

  async logout() {
    try {
      await signOut(auth);
    } catch (error) {
      console.error("Logout failed", error);
    }
  }
}

export const authState = new AuthState();
