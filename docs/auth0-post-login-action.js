/**
 * Auth0 Post Login Action — Pass Through IdP Groups
 *
 * Deploy this as a Post Login Action in the Auth0 Dashboard:
 *   Actions → Flows → Login → Custom → Add Action
 *
 * This action passes through the user's IdP groups (from SAML/OIDC federation)
 * as a custom access-token claim. The Baukweli backend resolves the group names
 * to application roles using per-tenant mappings stored in the database.
 *
 * It tries raw IdP groups first (event.user.groups), then falls back to Auth0
 * roles (event.authorization.roles) for backward compatibility.
 *
 * The backend resolution chain:
 *   1. groups claim → DB role_mappings lookup → highest-privilege match
 *   2. direct role claim fallback (backward compat)
 *   3. VIEWER default
 */
exports.onExecutePostLogin = async (event, api) => {
  const ns = 'https://baukweli.com/';

  // Try raw IdP groups first, fall back to Auth0 roles
  const groups = event.user.groups || event.authorization?.roles || [];

  if (groups.length) {
    api.accessToken.setCustomClaim(`${ns}groups`, groups);
    // Backward compat: set direct role claim to first group
    api.accessToken.setCustomClaim(`${ns}role`, groups[0]);
  }
};
