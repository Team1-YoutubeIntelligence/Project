import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { AuthProvider } from "./AuthContext";
import LandingPage from "./LandingPage";
import App from "./App"; // your current dashboard

export default function AppRouter() {
  return (
    <AuthProvider>
      <Router>
        <Routes>
          {/* Landing page */}
          <Route path="/" element={<LandingPage />} />

          {/* Your existing app */}
          <Route path="/dashboard" element={<App />} />
        </Routes>
      </Router>
    </AuthProvider>
  );
}