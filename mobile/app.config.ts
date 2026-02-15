import "dotenv/config";
import { ExpoConfig, ConfigContext } from "expo/config";

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: "Baukweli",
  slug: "baukweli",
  version: "1.0.0",
  orientation: "portrait",
  icon: "./assets/icon.png",
  userInterfaceStyle: "automatic",
  newArchEnabled: true,
  scheme: "baukweli",
  splash: {
    image: "./assets/splash-icon.png",
    resizeMode: "contain",
    backgroundColor: "#1a1a2e",
  },
  ios: {
    supportsTablet: true,
    bundleIdentifier: "com.baukweli.mobile",
  },
  android: {
    adaptiveIcon: {
      foregroundImage: "./assets/adaptive-icon.png",
      backgroundColor: "#1a1a2e",
    },
    package: "com.baukweli.mobile",
  },
  web: {
    favicon: "./assets/favicon.png",
    bundler: "metro",
  },
  extra: {
    auth0Domain: process.env.AUTH0_DOMAIN || "baukweli-dev.eu.auth0.com",
    auth0ClientId: process.env.AUTH0_CLIENT_ID || "bK2uvxraLYzgG3CbTCEmswo1YfYCprKn",
    auth0Audience: process.env.AUTH0_AUDIENCE || "https://baukweli-dev.eu.auth0.com/api/v2/",
    apiUrl: process.env.API_URL || "http://localhost:8000/api/v1",
  },
  plugins: [
    "expo-router",
    [
      "expo-notifications",
      {
        defaultChannel: "task-dispatch",
      },
    ],
    [
      "expo-camera",
      {
        cameraPermission:
          "Allow Baukweli to access your camera for inspection photos.",
      },
    ],
    [
      "expo-image-picker",
      {
        photosPermission:
          "Allow Baukweli to access your photos for inspection uploads.",
      },
    ],
  ],
});
