export default function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-heading text-xl font-bold ${className}`}>
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden><rect x="1" y="1" width="24" height="24" fill="none" stroke="#D5FF45" strokeWidth="2" />
        <path d="M6 19 L13 7 L20 19" fill="none" stroke="#D5FF45" strokeWidth="2" /><circle cx="13" cy="15" r="2" fill="#D5FF45" /></svg>
      FixForward
    </span>
  );
}
