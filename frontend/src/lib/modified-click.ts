// Whether a click on a link asks for a new tab or window, which is left to the browser.
export const isModifiedClick = (e: React.MouseEvent) => e.metaKey || e.ctrlKey || e.shiftKey || e.altKey;
