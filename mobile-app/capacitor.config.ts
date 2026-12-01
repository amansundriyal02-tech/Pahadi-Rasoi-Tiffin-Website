import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "in.co.pahadirasoyi.app",
  appName: "Pahadi Rasoyi",
  webDir: "www",
  server: {
    // Loads the existing production website so the app shares its menu,
    // subscriptions, checkout and backend without duplicating business logic.
    url: "https://pahadirasoi.co.in",
    cleartext: false,
    allowNavigation: ["pahadirasoi.co.in", "www.pahadirasoi.co.in", "pahadi-rasoi-tiffin-website.onrender.com"]
  }
};

export default config;
