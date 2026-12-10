import { API_BASE_URL } from "../config";

import { useEffect, useState } from "react";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "../firebase";


export default function SecureImage({
  src,
  alt = "Product image",
  className,
  style,
  ...props
}) {

  const [imageUrl, setImageUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {

    let active = true;
    let objectUrl = null;

    const controller = new AbortController();

    setImageUrl("");
    setLoading(true);
    setError(false);

    const unsubscribe = onAuthStateChanged(
      auth,
      async (user) => {

        if (!active) return;

        setImageUrl("");

        if (objectUrl) {
          URL.revokeObjectURL(objectUrl);
          objectUrl = null;
        }

        setLoading(true);
        setError(false);

        try {

          if (!src) {
            throw new Error("Image unavailable");
          }

          const url = new URL(
            src,
            API_BASE_URL
          );

          // Allow existing external product images
          // without sending Firebase credentials

          const apiOrigin = new URL(API_BASE_URL).origin;

          const trustedOrigins = new Set([
            apiOrigin,
            "http://localhost:8000",
            "http://127.0.0.1:8000"
          ]);

          const isProtectedUpload =
            trustedOrigins.has(url.origin) &&
            url.pathname.startsWith("/uploads/");

          if (!isProtectedUpload) {

            if (!["http:", "https:"].includes(url.protocol)) {
              throw new Error("Invalid image URL");
            }

            if (active) {
              setImageUrl(url.href);
            }

            return;
          }

          // Require authenticated student

          if (!user || !user.emailVerified) {
            throw new Error("Authentication required");
          }

          const token = await user.getIdToken();

          // Retrieve the image securely

          const target = new URL(
            url.pathname,
            apiOrigin
          );

          const response = await fetch(target.href, {
            method: "GET",
            headers: {
              Authorization: `Bearer ${token}`
            },
            signal: controller.signal,
            cache: "no-store",
            redirect: "error"
          });

          if (!response.ok) {
            throw new Error(
              `Image request failed: ${response.status}`
            );
          }

          const blob = await response.blob();

          if (!active || auth.currentUser?.uid !== user.uid) {
            return;
          }

          objectUrl = URL.createObjectURL(blob);

          setImageUrl(objectUrl);

        } catch (err) {

          if (active && err.name !== "AbortError") {

            console.warn(
              "Secure image loading failed:",
              err.message
            );

            setError(true);
          }

        } finally {

          if (active) {
            setLoading(false);
          }
        }
      }
    );

    return () => {

      active = false;

      controller.abort();

      unsubscribe();

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };

  }, [src]);


  if (loading || error || !imageUrl) {

    return (
      <div
        className={className}
        style={{
          ...style,
          minHeight: "120px",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          backgroundColor: "#f1f5f9",
          color: "#64748b",
          fontSize: "14px"
        }}
      >
        {loading
          ? "Loading image..."
          : "Image unavailable"}
      </div>
    );
  }


  return (
    <img
      {...props}
      src={imageUrl}
      alt={alt}
      className={className}
      style={style}
      onError={() => setError(true)}
    />
  );
}
    