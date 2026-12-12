import { useEffect, useState } from "react";

/** Light / dark mode, remembered between visits. */
export function useTheme() {
  const [dark, setDark] = useState(() => localStorage.getItem("smartNotesTheme") === "dark");
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("smartNotesTheme", dark ? "dark" : "light");
  }, [dark]);
  return { dark, toggle: () => setDark((d) => !d) };
}
