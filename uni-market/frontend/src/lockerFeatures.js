import { hardwareMode } from "./firebase";

export const lockerEnabled =
  hardwareMode ||
  import.meta.env.VITE_LOCKER_ENABLED === "true";
