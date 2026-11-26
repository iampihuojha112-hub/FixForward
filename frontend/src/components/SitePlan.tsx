// Original illustration: a floor plan with a cluster of repeat reports. Not real data.
export default function SitePlan() {
  return (
    <svg viewBox="0 0 520 420" role="img" aria-label="Illustration: floor plan with repeated reports clustered in one area" className="w-full h-auto">
      <defs><pattern id="g" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" fill="none" stroke="#F2F5F3" strokeOpacity=".07" /></pattern></defs>
      <rect width="520" height="420" fill="url(#g)" />
      <g fill="none" stroke="#F2F5F3" strokeOpacity=".55" strokeWidth="1.5">
        <rect x="30" y="30" width="460" height="360" /><path d="M30 170H250M330 170H490M250 30V120M250 220V390M370 170V390M110 170V390" />
        <path d="M250 120V170M250 170V220" strokeOpacity=".15" />
      </g>
      <g fontSize="11" fill="#F2F5F3" fillOpacity=".6" fontFamily="Noto Sans,sans-serif">
        <text x="42" y="48">Block A</text><text x="262" y="48">Block B</text><text x="262" y="236">Utility</text><text x="42" y="188">Corridor 2</text>
      </g>
      {[[300, 250], [322, 268], [296, 282], [340, 246]].map(([x, y], i) => (
        <g key={i}><circle cx={x} cy={y} r="14" fill="#38BDF8" fillOpacity=".15" /><circle cx={x} cy={y} r="4.5" fill="#38BDF8" /></g>))}
      <circle cx="315" cy="262" r="52" fill="none" stroke="#D5FF45" strokeWidth="2" strokeDasharray="6 5" />
      {[[90, 90], [420, 110], [180, 330]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r="4.5" fill="#F59E0B" />)}
      <g fontSize="11" fontFamily="Noto Sans,sans-serif"><rect x="370" y="318" width="112" height="44" fill="#101820" stroke="#D5FF45" />
        <text x="380" y="335" fill="#D5FF45" fontWeight="600">Recurring pattern</text><text x="380" y="351" fill="#F2F5F3" fillOpacity=".8">4 reports · 60 days</text></g>
    </svg>
  );
}
