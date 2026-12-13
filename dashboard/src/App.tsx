import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { ClerkGate } from "@/components/clerk";
import Review from "@/pages/Review";
import Overview from "@/pages/Overview";
import Approvals from "@/pages/Approvals";
import AuditTrail from "@/pages/AuditTrail";
import AuditSample from "@/pages/AuditSample";
import Learning from "@/pages/Learning";
import Landing from "@/pages/Landing";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/app" element={<ClerkGate><AppShell /></ClerkGate>}>
        <Route index element={<Navigate to="overview" replace />} />
        <Route path="overview" element={<Overview />} />
        <Route path="review" element={<Review />} />
        <Route path="approvals" element={<Approvals />} />
        <Route path="audit-trail" element={<AuditTrail />} />
        <Route path="audit-sample" element={<AuditSample />} />
        <Route path="learning" element={<Learning />} />
      </Route>
    </Routes>
  );
}
