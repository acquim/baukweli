/**
 * Root index - redirects to briefing tab
 */

import { Redirect } from 'expo-router';

export default function Index() {
  return <Redirect href="/(tabs)/briefing" />;
}
