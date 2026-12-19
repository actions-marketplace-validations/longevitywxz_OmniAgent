/** The same two source rows appear in the built-in sales example. */
export const brand=<strong className="brand">
  <svg viewBox="0 0 40 40" aria-hidden="true">
    <path fill="#77edce" fillRule="evenodd" d="M20 1 38 11V29L20 39 2 29V11ZM20 8 8 15v10l12 7 12-7V15Z"/>
    <path d="m13.5 20 4.7 4.6L27 15.5" fill="none" stroke="white" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>OmniAgent</strong>

export function Proof(){
 return <svg className="proof" viewBox="0 0 560 318" role="img" aria-label="销售周报示例。静安第二周销售额在原始表中为 68 万元，报告写成 86 万元，需复核第 3 条数据。">
    <defs>
      <linearGradient id="glass" x2="0.9" y2="1">
        <stop stopColor="#295474"/><stop offset="1" stopColor="#133149"/>
      </linearGradient>
      <linearGradient id="sheet" x2="0.6" y2="1">
        <stop stopColor="white"/><stop offset="1" stopColor="#d6e9f2"/>
      </linearGradient>
      <linearGradient id="thread">
        <stop stopColor="#7fffd9"/><stop offset="1" stopColor="#fcb968"/>
      </linearGradient>
      <pattern id="dots" width="17" height="17" patternUnits="userSpaceOnUse">
        <circle cx="4" cy="4" r="1.2" fill="#80c6df" opacity=".38"/>
      </pattern>
    </defs>
    <rect x="0" y="0" width="550" height="306" fill="url(#dots)"/>
    <g transform="translate(15 34) rotate(-4 146 100)">
      <rect x="6" y="14" width="302" height="195" rx="12" fill="#122d43" stroke="#345b73"/>
      <rect width="302" height="195" rx="12" fill="url(#glass)" stroke="#678da6"/>
      <g fill="white" fontSize="16">
        <rect x="20" y="18" width="18" height="16" fill="none" rx="2" stroke="#77edce" strokeWidth="2"/>
        <path d="M20 24h18M26 24v10" stroke="#77edce" strokeWidth="2"/>
        <text x="49" y="33" fontWeight="600">原始数据.csv</text>
        <path d="M18 47H284M18 80H284M18 112H284M18 144H284" stroke="#ffffff26"/>
        <g fill="#bbd6e9" fontSize="14"><text x="22" y="69">门店</text><text x="96" y="69">周次</text><text x="182" y="69">销售额</text></g>
        <text x="22" y="101">徐汇</text><text x="96" y="101">第 1 周</text><text x="182" y="101">76</text>
        <text x="22" y="133">徐汇</text><text x="96" y="133">第 2 周</text><text x="182" y="133">92</text>
        <rect x="15" y="148" rx="4" width="216" height="35" fill="#61ffcd" fillOpacity=".12"/>
        <text x="22" y="171">静安</text><text x="96" y="171">第 2 周</text>
        <rect x="170" y="148" width="47" height="35" rx="5" fill="#7fffd9"/>
        <text x="180" y="172" fontWeight="700" fontSize="21" fill="#0b3a3e">68</text>
      </g>
    </g>
    <g transform="translate(293 68) rotate(4 120 110)">
      <rect x="4" y="10" width="238" height="218" rx="12" fill="#87a9b8" stroke="#c4dfe7"/>
      <rect x="2" y="5" width="238" height="218" rx="12" fill="#bdced8" stroke="#dbe8ef"/>
      <rect width="238" height="218" rx="12" fill="url(#sheet)"/>
      <g fill="#122e45">
        <text x="22" y="42" fontSize="19" fontWeight="700">销售周报</text>
        <path d="M22 58H216" stroke="#baccd5"/>
        <text x="22" y="89" fontSize="15">静安门店 · 第 2 周</text>
        <rect x="19" y="101" width="78" height="57" rx="6" fill="#ffe0ad" stroke="#d28a31"/>
        <text x="33" y="144" fontWeight="700" fontSize="42">86</text>
        <text x="106" y="142" fontSize="18">万元</text>
        <path d="M24 178h183M24 193h125" stroke="#b3cbd4" strokeWidth="5" strokeLinecap="round"/>
      </g>
    </g>
    <path d="M236 195C274 195 260 253 287 253Q300 253 300 236V206Q300 193 312 193" stroke="#0c293d" strokeWidth="6" fill="none"/>
    <path d="M236 195C274 195 260 253 287 253Q300 253 300 236V206Q300 193 312 193" stroke="url(#thread)" strokeWidth="3" fill="none"/>
    <circle cx="236" cy="195" r="5" fill="#7fffd9"/><circle cx="311" cy="193" r="5" fill="#ffbb5e" stroke="#513a25" strokeWidth="1.5"/>
    <g transform="translate(414 37)">
      <rect width="110" height="43" rx="22" fill="#ffe0ad"/>
      <circle cx="24" cy="21" r="10" fill="none" stroke="#703d0e" strokeWidth="2"/>
      <path d="M24 16v6m0 4v.2" stroke="#703d0e" strokeWidth="2.5" strokeLinecap="round"/>
      <text x="42" y="27" fontSize="17" fill="#703d0e" fontWeight="700">需复核</text>
    </g>
  </svg>
}
