/**
 * Auth0 Post Login Action — Pass Through IdP Groups & Profile
 *
 * Deploy this as a Post Login Action in the Auth0 Dashboard:
 *   Actions → Flows → Login → Custom → Add Action
 *
 * IMPORTANT: The namespace (ns) below must match your backend's
 * AUTH0_CLAIM_NAMESPACE env var. If AUTH0_CLAIM_NAMESPACE is empty,
 * the backend derives it as "https://<AUTH0_DOMAIN>/".
 *
 * This action passes through the user's IdP groups (from SAML/OIDC federation)
 * as custom access-token claims. The backend resolves the group names
 * to application roles using per-tenant mappings stored in the database.
 *
 * It tries raw IdP groups first (event.user.groups), then falls back to Auth0
 * roles (event.authorization.roles) for backward compatibility.
 *
 * When this action is NOT deployed, the backend falls back to:
 *   1. Auth0 Management API (M2M) to fetch user roles
 *   2. /userinfo endpoint for email/name
 *
 * Backend resolution chain:
 *   1. groups claim → direct role match or DB role_mappings lookup
 *   2. direct role claim fallback (backward compat)
 *   3. VIEWER default
 */
exports.onExecutePostLogin = async (event, api) => {
  // Must match AUTH0_CLAIM_NAMESPACE in backend .env
  const ns = 'https://baukweli-dev.eu.auth0.com/';

  // Always pass through user profile info
  api.accessToken.setCustomClaim(`${ns}email`, event.user.email);
  api.accessToken.setCustomClaim(`${ns}name`, event.user.name || event.user.nickname || event.user.email);

  // Try raw IdP groups first, fall back to Auth0 roles
  const groups = event.user.groups || event.authorization?.roles || [];

  if (groups.length) {
    api.accessToken.setCustomClaim(`${ns}groups`, groups);
    // Backward compat: set direct role claim to first group
    api.accessToken.setCustomClaim(`${ns}role`, groups[0]);
  }
};
