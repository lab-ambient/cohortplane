// Cohortplane's authored 24px outline icons. Labels remain visible alongside icons.
const paths = {
 overview:'<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
 nodes:'<rect x="3" y="3" width="7" height="6" rx="1"/><rect x="14" y="15" width="7" height="6" rx="1"/><rect x="3" y="15" width="7" height="6" rx="1"/><path d="M6.5 9v6m0-3h11v3"/>',
 models:'<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5"/>',
 runs:'<circle cx="12" cy="12" r="9"/><path d="m10 8 6 4-6 4V8Z"/>',
 train:'<path d="M4 7h15l-4-4m4 14H4l4 4M4 7v5m15 5v-5"/>',
 evaluate:'<path d="M4 20V4m0 16h16M8 16v-4m5 4V8m5 8V5"/>',
 deployments:'<path d="M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6"/>',
 apps:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 17.5h7m-3.5-3.5v7"/>',
 access:'<circle cx="8" cy="9" r="5"/><path d="m12 13 9 8m-3-3 3-3m-6 0 3-3"/>',
 audit:'<path d="M7 3h10v4H7zM7 5H4v16h16V5h-3M8 12h8m-8 4h6"/>',
 database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
 shield:'<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z"/><path d="m8 12 3 3 5-6"/>',
 lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/>',
 check:'<path d="m5 12 4 4L19 6"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
 error:'<circle cx="12" cy="12" r="9"/><path d="M12 7v6m0 3v1"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',
 arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
 refresh:'<path d="M20 8a8 8 0 0 0-14-3L3 8m0-5v5h5M4 16a8 8 0 0 0 14 3l3-3m0 5v-5h-5"/>',
 plus:'<path d="M12 4v16M4 12h16"/>',
 inspect:'<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
 exit:'<path d="M10 4H4v16h6m4-12 4 4-4 4m-6-4h10"/>',
 branch:'<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M6 7v10m12-10v3c0 4-12 2-12 6"/>',
 pause:'<path d="M8 5v14M16 5v14"/>',
};
export function icon(name, extra='') { return `<svg class="icon ${extra}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${paths[name] || paths.models}</svg>`; }
export const statusIcon = status => icon(({succeeded:'check',failed:'error',cancelled:'close',queued:'clock',leased:'runs',running:'runs',online:'check',offline:'pause',active:'check',revoked:'lock',enabled:'check',disabled:'pause'})[status] || 'clock');
