import { describe, expect, it } from "vitest";
import {
  resolveSemanticRole,
  isActiveStatus,
  isKnownStatus,
  STATUS_VOCABULARY,
  SEMANTIC_ROLES,
  SEMANTIC_ROLE_CLASSES,
} from "@/lib/design/semantics";

describe("resolveSemanticRole", () => {
  it("maps every canonical status to one of the seven frozen semantic roles", () => {
    for (const status of STATUS_VOCABULARY) {
      const role = resolveSemanticRole(status);
      expect(SEMANTIC_ROLES).toContain(role);
    }
  });

  it("maps evidence-support statuses to their correct semantic role", () => {
    expect(resolveSemanticRole("observed")).toBe("observation");
    expect(resolveSemanticRole("retrieved")).toBe("context");
    expect(resolveSemanticRole("supported")).toBe("supported");
    expect(resolveSemanticRole("verified")).toBe("supported");
    expect(resolveSemanticRole("insufficient")).toBe("insufficient");
    expect(resolveSemanticRole("pending_human")).toBe("human");
    expect(resolveSemanticRole("failed")).toBe("failed");
    expect(resolveSemanticRole("contradicted")).toBe("failed");
    expect(resolveSemanticRole("unsupported")).toBe("failed");
    expect(resolveSemanticRole("unavailable")).toBe("unavailable");
    expect(resolveSemanticRole("skipped")).toBe("unavailable");
    expect(resolveSemanticRole("not_assessable")).toBe("unavailable");
  });

  it("never resolves not_assessable to failed -- a validator that cannot decide is not a proven failure", () => {
    expect(resolveSemanticRole("not_assessable")).not.toBe("failed");
  });

  it("fails safe for an unknown status: never throws, never resolves to a positive-looking role", () => {
    expect(() => resolveSemanticRole("totally_made_up_status")).not.toThrow();
    const role = resolveSemanticRole("totally_made_up_status");
    expect(role).toBe("unavailable");
    expect(role).not.toBe("supported");
  });

  it("fails safe for empty string input", () => {
    expect(resolveSemanticRole("")).toBe("unavailable");
  });

  it("resolves the real ARGUS_CAUSAL_GROUNDING_V3 'insufficient_evidence' literal to the insufficient (amber) role, not the unavailable (gray) fallback", () => {
    expect(resolveSemanticRole("insufficient_evidence")).toBe("insufficient");
  });
});

describe("isActiveStatus", () => {
  it("marks running and pending_human as active", () => {
    expect(isActiveStatus("running")).toBe(true);
    expect(isActiveStatus("pending_human")).toBe(true);
  });

  it("does not mark terminal statuses as active", () => {
    expect(isActiveStatus("completed")).toBe(false);
    expect(isActiveStatus("failed")).toBe(false);
    expect(isActiveStatus("unknown_status")).toBe(false);
  });
});

describe("isKnownStatus", () => {
  it("recognizes every canonical status", () => {
    for (const status of STATUS_VOCABULARY) {
      expect(isKnownStatus(status)).toBe(true);
    }
  });

  it("rejects an unknown status", () => {
    expect(isKnownStatus("not_a_real_status")).toBe(false);
  });
});

describe("SEMANTIC_ROLE_CLASSES", () => {
  it("has a complete, distinct class set for every semantic role", () => {
    const dots = SEMANTIC_ROLES.map((role) => SEMANTIC_ROLE_CLASSES[role].dot);
    expect(new Set(dots).size).toBe(SEMANTIC_ROLES.length);
  });
});
