import { clsx, type ClassValue } from "clsx"
import { extendTailwindMerge } from "tailwind-merge"

/**
 * tailwind-merge only knows Tailwind's default font-size scale. Without this
 * extension it reads ARGUS's custom type-scale utilities (`text-page-title`,
 * `text-meta`, ...) as text *colours*, so `cn("text-page-title
 * text-text-primary")` silently dropped the size and every PageTitle /
 * MetaLabel rendered at the inherited 16px. Registering the scale (the
 * `--text-*` tokens in app/globals.css) keeps size and colour independent.
 */
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: ["display", "headline", "page-title", "section-title", "card-title", "meta", "annotation"],
    },
  },
})

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
