const rawAppName = process.env.NEXT_PUBLIC_APP_NAME?.trim();
const rawAppDescription = process.env.NEXT_PUBLIC_APP_DESCRIPTION?.trim();

export const APP_NAME = rawAppName || "ChatHRMS";
export const APP_DESCRIPTION =
  rawAppDescription || "Internal HR assistant and policy retrieval system.";
export const APP_TITLE = `${APP_NAME} — Enterprise Portal`;
