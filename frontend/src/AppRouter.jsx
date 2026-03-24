import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import LandingPage from "./LandingPage";
import App from "./App"; // your current dashboard

export default function AppRouter() {
  return (
    <Router>
      <Routes>
        {/* Landing page */}
        <Route path="/" element={<LandingPage />} />

        {/* Your existing app */}
        <Route path="/dashboard" element={<App />} />
      </Routes>
    </Router>
  );
}