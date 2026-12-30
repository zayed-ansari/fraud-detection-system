# UserBank frontend
React + Vite customer portal and read-only fraud analyst console for the existing Python fraud detection project.

Run the Python services and register the portal blueprint first (see USERBANK_SETUP.md in the parent folder). Then `npm ci`, `npm run dev`, and open http://127.0.0.1:3000. The frontend always uses the real local API, proxied to Flask on port 5000. No Gemini API key, environment variables, browser-generated users, or mock transactions are needed.

The name UserBank is a project label for a fictional banking simulation, not a real bank. All amounts are simulated.
