import { useState, type FormEvent, type ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const KEY = "counterfoil.clerk";

export function useClerk(): [string, (name: string) => void] {
  const [name, setName] = useState(() => localStorage.getItem(KEY) ?? "");
  const save = (n: string) => { localStorage.setItem(KEY, n); setName(n); };
  return [name, save];
}

export function ClerkGate({ children }: { children: ReactNode }) {
  const [name, setName] = useClerk();
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  if (name) return <>{children}</>;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) { setError("Enter your name first."); return; }
    setName(draft.trim());
  };
  return (
    <div className="grid min-h-dvh place-items-center bg-background p-6">
      <Card className="w-full max-w-sm p-6">
        <h1 className="text-lg font-semibold">Who is reviewing?</h1>
        <p className="mt-1 text-sm text-muted-foreground">Your name goes with every verdict, so the report can tell a person's verdicts from the simulated clerk's.</p>
        <form onSubmit={submit} className="mt-4 space-y-2">
          <label htmlFor="clerk" className="text-sm font-medium">Your name</label>
          <input id="clerk" value={draft} onChange={(e) => { setDraft(e.target.value); setError(""); }} placeholder="Krishna Mathur"
            className="flex h-10 w-full rounded-lg border border-input bg-background px-3.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" />
          {error && <p className="text-xs text-danger">{error}</p>}
          <Button type="submit" className="w-full">Start reviewing</Button>
        </form>
      </Card>
    </div>
  );
}
