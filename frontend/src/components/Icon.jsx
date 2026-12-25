const paths = {
  dashboard: 'M3 3h7v7H3V3zm11 0h7v4h-7V3zM3 14h7v7H3v-7zm11-3h7v10h-7V11z',
  inspector: 'M4 4h16v16H4V4zm4 4h8M8 12h8M8 16h5',
  approvals: 'M9 11l2 2 4-5M5 3h14v18H5V3z',
  audit: 'M6 3h12v18H6V3zm3 5h6M9 12h6M9 16h4',
  settings: 'M12 15.5a3.5 3.5 0 100-7 3.5 3.5 0 000 7zm8-3.5l-2-.5-.5-1.2.9-1.9-2.1-2.1-1.9.9-1.2-.5-.5-2h-3l-.5 2-1.2.5-1.9-.9-2.1 2.1.9 1.9-.5 1.2-2 .5v3l2 .5.5 1.2-.9 1.9 2.1 2.1 1.9-.9 1.2.5.5 2h3l.5-2 1.2-.5 1.9.9 2.1-2.1-.9-1.9.5-1.2 2-.5v-3z',
  shield: 'M12 2l7 3v6c0 5-3 8.5-7 10-4-1.5-7-5-7-10V5l7-3zm-3 9l2 2 4-5',
  search: 'M10.5 18a7.5 7.5 0 100-15 7.5 7.5 0 000 15zm5.5-2l5 5',
  bell: 'M18 8a6 6 0 00-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9zm-4 12h-4',
  chevron: 'M9 18l6-6-6-6',
  check: 'M5 12l4 4L19 6',
  alert: 'M12 3l9 17H3L12 3zm0 6v5m0 3v.1',
  clock: 'M12 22a10 10 0 100-20 10 10 0 000 20zm0-15v5l3 2',
  arrow: 'M5 12h14m-5-5l5 5-5 5',
  menu: 'M4 6h16M4 12h16M4 18h16',
  close: 'M6 6l12 12M18 6L6 18',
  chat: 'M4 5h16v11H9l-5 4v-4H4V5zm4 4h8M8 12h5',
}

export default function Icon({ name, size = 18, className = '' }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name] || paths.shield} />
    </svg>
  )
}
