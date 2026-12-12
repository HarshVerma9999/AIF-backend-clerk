import { Hammer } from "lucide-react";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

export default function Placeholder({ title }: { title: string }) {
  return (
    <div className="space-y-6">
      <PageHeader title={title} />
      <EmptyState icon={Hammer} title="This page arrives in the next pull request" description="The Review queue works now. Overview, Approvals and Audit trail come next, then Audit sample and Learning." />
    </div>
  );
}
