# iOS distribution for Meshchat neXt

[neXt iOS distribution](../../.github/workflows/next-testflight.yml) uses the published neXt inputs and the Release configuration for iPhone and iPad. It targets `org.meshchat.next.ios`. Personal previews, the inspection build and Family use separate identifiers. Keep their profiles separate.

## Run modes

| Mode | Result | Apple credentials |
|---|---|---|
| `check` (default) | Generates the Store project and validates an unsigned archive on macOS. Runs on pull requests affecting this path. | None |
| `sign` | Archives, verifies the signed app, exports an internal IPA locally on the runner and discards it. | Distribution certificate, password and neXt profile |
| `upload` | Archives, verifies and sends one internal-only build to App Store Connect. | Signing inputs plus a team App Store Connect API key |
| `store-upload` | Uploads a build eligible for App Store selection after processing. | Same inputs as `upload`, plus the commit pin below |

The signed modes require manual dispatch from the main branch of HK1200/Meshchat-neXt-Family. The repository switch must be enabled. A skipped signing job does not show that signing worked.

For `store-upload`, set the repository Actions variable `NEXT_APPLE_STORE_SHA` to the reviewed 40-character commit on `main`. Dispatch on that commit and clear the variable after the job. Verify the processed build number, version and audience before assigning it to testers. Use the same tested build for review. Uploading does not submit the app or release it. The normal `upload` mode always stays internal even while the pin is set.

## Configure after membership activation

1. Check for an existing app record and explicit App ID on the intended Apple team. Use the Store identifier above. Enable Push Notifications and generate an iOS App Store Connect profile for the matching Apple Distribution certificate. A development or device profile will fail. The team prefix must match the new team ID.
2. Restrict the GitHub environment `next-ios-beta` to the main branch. Set environment variable `NEXT_APPLE_TEAM_ID` to the ten-character Apple team ID. Store the inputs below as environment secrets. Keep them out of commits, chat, build logs and artifacts.
3. Set the repository Actions variable `NEXT_APPLE_DISTRIBUTION_ENABLED` to `true` only after the environment is configured. Family's switch and environment are independent.
4. Run `check`, then `sign` on the reviewed main commit. Confirm the job ran and the local export succeeded. For delivery, run `upload` on the same commit. Each dispatch assigns its own build number from the workflow run number and attempt. Verify the processed build in TestFlight before distributing it to internal testers. If an upload result is ambiguous, check App Store Connect before retrying.
5. Disable the repository switch to pause future signed runs. Never revoke a shared certificate as a routine way to pause uploads.

| Environment secret | Content |
|---|---|
| `NEXT_APPLE_PROFILE_BASE64` | Base64 of the neXt production mobileprovision file |
| `APPLE_CERTIFICATE_BASE64` | Base64 of the Apple Distribution certificate and private key exported as a password-protected PKCS#12 file |
| `APPLE_CERTIFICATE_PASSWORD` | Password for the PKCS#12 file |
| `APPLE_CONNECT_KEY_BASE64` | Base64 of the authorized team API key file for upload |
| `APPLE_CONNECT_KEY_ID` | API key ID |
| `APPLE_CONNECT_ISSUER_ID` | Team API issuer ID |

The workflow installs the profile without overwriting an existing one and uses a temporary keychain on a hosted macOS runner. It checks the embedded profile, certificate, app ID, team, production push entitlement, build number, privacy files and packaged runtime before export. An internal build cannot be submitted for public release. Profile validation does not establish delivery through APNs or PushKit.

[Apple beta distribution guidance](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases/)
