const rawAppName = process.env.NEXT_PUBLIC_APP_NAME?.trim();
const rawAppDescription = process.env.NEXT_PUBLIC_APP_DESCRIPTION?.trim();

export const APP_NAME = rawAppName || "ChatHRMS";
export const APP_DESCRIPTION =
  rawAppDescription || "Internal HR assistant and policy retrieval system.";
export const APP_TITLE = `${APP_NAME} — Enterprise Portal`;

// Support contact shown in the AI disclaimer and on the sign-in screen.
// Configured via env so the address is not baked into JSX; see
// frontend/.env.local.example. An email address becomes a mailto: link, a
// URL is used as-is, so either form works.
const rawSupportContact = process.env.NEXT_PUBLIC_SUPPORT_CONTACT?.trim();
const rawSupportLabel = process.env.NEXT_PUBLIC_SUPPORT_LABEL?.trim();

export const SUPPORT_CONTACT = rawSupportContact || "";
export const SUPPORT_LABEL = rawSupportLabel || "HR / IT Support";

/** Href for the support contact, or null when nothing is configured. */
export const SUPPORT_HREF = (() => {
  if (!SUPPORT_CONTACT) return null;
  if (/^(https?:|mailto:|tel:)/i.test(SUPPORT_CONTACT)) return SUPPORT_CONTACT;
  if (SUPPORT_CONTACT.includes("@")) return `mailto:${SUPPORT_CONTACT}`;
  return null;
})();
