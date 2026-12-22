export function InstagramSetupGuide({ unified }: { unified: boolean }) {
  return (
    <details key={String(unified)} className="rounded-xl bg-slate-50 p-4 text-sm leading-6 text-slate-600">
      <summary className="cursor-pointer font-semibold text-ink">
        {unified ? "How to connect without a Facebook Page" : "How to get a Page access token"}
      </summary>
      {unified ? (
        <ol className="mt-3 list-decimal space-y-2 pl-5">
          <li>In <a className="text-coral underline" href="https://developers.facebook.com/apps/" target="_blank" rel="noreferrer">Meta for Developers</a>, create or open an app owned by a business portfolio. Choose <strong>Manage messaging &amp; content on Instagram</strong>.</li>
          <li>Open <strong>Use cases → Customize → API setup with Unified login</strong>. Create an Instagram-compatible configuration with <code className="break-all">instagram_basic</code> and <code className="break-all">instagram_content_publish</code>. Keep Meta’s required permissions.</li>
          <li>Under <strong>Generate access tokens → Add account</strong>, invite your professional Instagram account as a tester.</li>
          <li>On Instagram web, accept under <strong>Settings → Website permissions → Apps and websites → Tester Invites</strong>.</li>
          <li>Back in Unified Login, choose <strong>Generate token</strong> and sign in. Paste the system-user token below and check the connected @username.</li>
        </ol>
      ) : (
        <ol className="mt-3 list-decimal space-y-2 pl-5">
          <li>Link your professional Instagram account to a Facebook Page you manage.</li>
          <li>In <a className="text-coral underline" href="https://developers.facebook.com/apps/" target="_blank" rel="noreferrer">Meta for Developers</a>, set up an app for Instagram with Facebook Login for Business.</li>
          <li>Choose your app in <a className="text-coral underline" href="https://developers.facebook.com/tools/explorer/" target="_blank" rel="noreferrer">Graph API Explorer</a>. Generate a user token with <code className="break-all">pages_show_list, pages_read_engagement, instagram_basic, instagram_content_publish</code>.</li>
          <li>Choose Get Page Access Token for the linked Page. Paste that Page token below.</li>
        </ol>
      )}
      {unified && <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started" target="_blank" rel="noreferrer" className="mt-3 inline-block text-coral underline">Meta’s Unified Login setup guide</a>}
    </details>
  )
}
