import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { ClerkGate } from "@/components/clerk";
import Review from "@/pages/Review";
import Placeholder from "@/pages/Placeholder";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/app/review" replace />} />
      <Route path="/app" element={<ClerkGate><AppShell /></ClerkGate>}>
        <Route index element={<Navigate to="review" replace />} />
        <Route path="review" element={<Review />} />
        <Route path="overview" element={<Placeholder title="Overview" />} />
        <Route path="audit-sample" element={<Placeholder title="Audit sample" />} />
        <Route path="approvals" element={<Placeholder title="Approvals" />} />
        <Route path="learning" element={<Placeholder title="Learning" />} />
        <Route path="audit-trail" element={<Placeholder title="Audit trail" />} />
      </Route>
    </Routes>
  );
}
