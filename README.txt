HOW TO RUN (Windows)
1. Install Python 3 from python.org (tick "Add Python to PATH").
2. Extract the zip. Open the HopeHands folder, type cmd in the address bar, press Enter.
3. py -m pip install -r requirements.txt
4. py app.py
5. Website: http://127.0.0.1:5000
   Admin:   http://127.0.0.1:5000/admin/login   (admin / HopeHands@2026)

EMAIL (optional): open .env with Notepad. Put your Gmail address in MAIL_USERNAME and a
Google "App Password" (needs 2-Step Verification) in MAIL_PASSWORD. Restart app.py.
Never share this file.

FILES: templates and static = front end, app.py = back end, hopehands.db = database.
