"use client";

import { useState } from "react";
import Link from "next/link";
import { ARCHITECTURE_TEASER_NODES, ARCHITECTURE_TRANSPORT_NOTE } from "@/lib/homepage/architecture-teaser";
import { CardTitle, Caption } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { FadeInNewData } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

/** A small interactive preview -- not the full `/architecture` React Flow
 * experience. Hover/click reveals one node's real-vs-simulated status;
 * never shows WebSocket as the current transport (Gate #21). */
export function ArchitectureTeaserSection() {
  const [activeNodeId, setActiveNodeId] = useState(ARCHITECTURE_TEASER_NODES[0].id);
  const activeNode = ARCHITECTURE_TEASER_NODES.find((node) => node.id === activeNodeId) ?? ARCHITECTURE_TEASER_NODES[0];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2" aria-label="Architecture components">
        {ARCHITECTURE_TEASER_NODES.map((node) => (
          <button
            key={node.id}
            type="button"
            onMouseEnter={() => setActiveNodeId(node.id)}
            onFocus={() => setActiveNodeId(node.id)}
            onClick={() => setActiveNodeId(node.id)}
            aria-pressed={activeNodeId === node.id}
            className={cn(
              "border px-3 py-1.5 font-mono text-xs transition-colors duration-[var(--motion-control)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
              activeNodeId === node.id
                ? "border-rule-emphasized bg-surface-selected text-text-primary"
                : "border-rule-quiet bg-surface-field text-text-secondary hover:text-text-primary",
              node.status === "simulated" ? "italic" : null,
            )}
          >
            {node.label}
          </button>
        ))}
      </div>

      <FadeInNewData motionKey={activeNode.id} className="border border-rule-standard bg-surface-annotation p-5">
        <CardTitle>{activeNode.label}</CardTitle>
        <Caption className="mt-1">{activeNode.description}</Caption>
        {activeNode.status === "simulated" ? (
          <Caption className="mt-1 text-semantic-insufficient">Simulated in this milestone.</Caption>
        ) : null}
      </FadeInNewData>

      <Caption>{ARCHITECTURE_TRANSPORT_NOTE}</Caption>

      <div>
        <Button size="sm" variant="outline" nativeButton={false} render={<Link href="/architecture" />}>
          Explore architecture
        </Button>
      </div>
    </div>
  );
}
