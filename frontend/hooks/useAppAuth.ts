/**
 * frontend/hooks/useAppAuth.ts
 *
 * Drop-in hook. Use this instead of useAuth() everywhere in the app.
 *
 * What it does:
 *  - Watches Clerk's isSignedIn / isLoaded state.
 *  - On first sign-in, calls POST /api/auth/sync once, stores our JWT,
 *    and caches the AppUser in state.
 *  - On sign-out, clears our JWT.
 *  - Exposes: isReady, isSignedIn, user, token, apiHeaders
 *
 * Usage:
 *   const { isReady, user, apiHeaders } = useAppAuth();
 *   // isReady is true once both Clerk has loaded AND our sync is done
 *
 *   // Making an API call:
 *   fetch("/api/guide", { method: "POST", headers: apiHeaders, body: ... })
 */

"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { useAuth } from "@clerk/nextjs";
import { syncUser, getStoredToken, clearToken, AppUser } from "@/lib/auth";

interface AppAuthState {
  /** True once Clerk has loaded AND our own sync/token check is complete. */
  isReady: boolean;
  isSignedIn: boolean;
  user: AppUser | null;
  /** Our own JWT — use this in fetch Authorization headers. */
  token: string | null;
  /** Pre-built headers object for fetch calls: { "Content-Type", Authorization } */
  apiHeaders: Record<string, string>;
  /** Clears any cached app JWT and re-syncs it from Clerk. */
  refreshAuth: () => Promise<string | null>;
}

/** Decode a JWT and return true if it's expired (or unparseable). */
function isTokenExpired(token: string): boolean {
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    // exp is in seconds; subtract 60s buffer to refresh slightly before expiry
    return typeof payload.exp === "number" && payload.exp - 60 < Date.now() / 1000;
  } catch {
    return true; // treat unparseable tokens as expired
  }
}

export function useAppAuth(): AppAuthState {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [user, setUser] = useState<AppUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [synced, setSynced] = useState(false);

  const doSync = useCallback(async () => {
    try {
      const appUser = await syncUser(getToken as () => Promise<string | null>);
      setUser(appUser);
      setToken(getStoredToken());
    } catch (err) {
      console.error("[useAppAuth] sync failed:", err);
    } finally {
      setSynced(true);
    }
  }, [getToken]);

  const refreshAuth = useCallback(async () => {
    clearToken();
    setToken(null);
    setSynced(false);
    await doSync();
    return getStoredToken();
  }, [doSync]);

  useEffect(() => {
    if (!isLoaded) return;

    if (isSignedIn) {
      const existing = getStoredToken();
      if (existing && !isTokenExpired(existing)) {
        // Token already in localStorage and still valid — skip sync
        setToken(existing);
        setSynced(true);
      } else {
        // No token, or token is expired/invalid — re-sync
        clearToken();
        doSync();
      }
    } else {
      // User signed out
      clearToken();
      setUser(null);
      setToken(null);
      setSynced(true);
    }
  }, [isLoaded, isSignedIn, doSync]);

  const isReady = isLoaded && synced;

  const apiHeaders = useMemo((): Record<string, string> => {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return headers;
  }, [token]);

  return {
    isReady,
    isSignedIn: !!isSignedIn,
    user,
    token,
    apiHeaders,
    refreshAuth,
  };
}
