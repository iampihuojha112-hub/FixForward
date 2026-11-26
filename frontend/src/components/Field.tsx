export default function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  return (
    <label className="block"><span className="block text-sm mb-1">{label}</span>{children}
      {error && <span role="alert" className="block text-sm text-red-400 mt-1">{error}</span>}</label>
  );
}
