export const THEME_STORAGE_KEY = "argus-theme";

/** Runs before first paint (see app/layout.tsx), so a saved light theme never
 * flashes dark. Dark is the default. */
export const THEME_BOOT_SCRIPT = `try{if(localStorage.getItem("${THEME_STORAGE_KEY}")==="light")document.documentElement.classList.replace("dark","light")}catch(e){}`;
