"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

export function NavLink({
  href,
  children,
  className,
  onNavigate,
}: {
  href: string;
  children: React.ReactNode;
  className?: string;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  const isActive = pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));

  return (
    <Link
      href={href}
      aria-current={isActive ? "page" : undefined}
      onClick={onNavigate}
      className={cn(
        "relative py-1 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring focus-visible:ring-offset-2 focus-visible:ring-offset-bg-base rounded-sm after:absolute after:-bottom-2 after:left-0 after:h-px after:w-full after:origin-left after:bg-text-primary after:transition-transform after:duration-[var(--motion-control)] after:ease-[var(--ease-instrument)]",
        isActive ? "text-text-primary after:scale-x-100" : "text-text-secondary hover:text-text-primary after:scale-x-0 hover:after:scale-x-100",
        className,
      )}
    >
      {children}
    </Link>
  );
}
