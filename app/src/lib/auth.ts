/**
 * AWS Amplify Authentication configuration
 */

import { Amplify } from 'aws-amplify';
import { getConfig } from './config';

/**
 * Configure Amplify Auth with Cognito settings
 */
export function configureAuth(): void {
  const config = getConfig();

  Amplify.configure({
    Auth: {
      Cognito: {
        userPoolId: config.VITE_USER_POOL_ID,
        userPoolClientId: config.VITE_USER_POOL_CLIENT_ID,
        loginWith: {
          email: true,
        },
      },
    },
  });
}

export default configureAuth;
