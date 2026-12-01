AI Grading System

An automated assignment grading pipeline for university departments. Students submit through Google Forms, lecturers define rubrics, and the system extracts each submission, scores it against the rubric with AI, records results in Google Sheets, and notifies people on Telegram.

Built at the Federal University of Wukari (FUW), Nigeria, by Awa Mark Awa.

The Problem

Marking assignments by hand in a large department does not scale:

A single course can have 300 students submitting at once, and each lecturer may handle several courses.
Marking takes days or weeks, so students get feedback after the topic has moved on.
Different markers, or the same marker on different days, apply the rubric inconsistently.
Submissions arrive as scattered PDFs on WhatsApp, email, and paper, which are easy to lose and hard to track.
Lecturers spend time on repetitive scoring instead of teaching.
The Solution

Each stage replaces a manual step:

Manual process	What this system does
Collecting scripts over WhatsApp and email	Students submit through a Google Form; files land in Google Drive automatically
Reading every script	A Python pipeline extracts text from each PDF
Scoring against a rubric by hand	An AI model scores each submission against the lecturer's rubric
Copying marks into a spreadsheet	Scores are written to Google Sheets automatically
Chasing students and lecturers with updates	A Telegram bot sends notifications

The lecturer stays in control: they create the rubric, and scores can be reviewed in the Sheet before release.

How It Works
Student -> Google Form -> Google Drive (PDF)
                              |
                              v
                     PDF text extraction
                              |
                              v
              Job queue -> AI scoring (Groq / Gemini)
                              |
                              v
                  Google Sheets (scores + feedback)
                              |
                              v
                      Telegram bot notification
A lecturer creates an assignment and its rubric.
Students submit a PDF through the Google Form.
The pipeline picks up new submissions from Drive and extracts the text.
Each submission is queued and scored against the rubric by the AI model.
Scores and feedback are written to Google Sheets.
The Telegram bot notifies the relevant people.
Tech Stack
Language: Python
Google services: Forms, Drive, Sheets
AI: Groq (prototype) and Gemini API
Notifications: Telegram bot
Processing: job queue for handling bursts of submissions without a local model
Design Decisions
Telegram instead of WhatsApp. The first version notified a WhatsApp group through a Python module. It worked in testing but was unreliable to deploy, so notifications moved to a Telegram bot.
Hosted inference with a job queue instead of a local model. Running a local model needs hardware the department does not have. A hosted API plus a queue keeps costs low and absorbs deadline-day spikes.
Google Workspace as the interface. Students and lecturers already use Forms, Drive, and Sheets, so there is nothing new to learn or install.
Target Scale
Stage	Scope
Now	One department: about 300 students and 15 lecturers (around 5 creating rubrics at a time, about 20 requests per 12 hours)
Next	Whole university: 5,000 to 7,000 students

Scope is currently assignments only. Online exams with cross-marking may come later.

Setup
Clone the repository:
bash
git clone https://github.com/Marcus-2008-Mark/Ai-grading-system-.git
cd Ai-grading-system-
Create a virtual environment and install dependencies:
bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
Create a Google Cloud service account, enable the Forms, Drive, and Sheets APIs, and download the key file. Share your Drive folder and Sheet with the service account email.
Create a .env file with your API keys (Groq or Gemini, Telegram bot token) and the path to your service account key.
Run the pipeline:
bash
python main.py

Never commit .env or service account key files. Both are listed in .gitignore.

Results

Add your measured numbers here once you have them, for example:

Average marking time per assignment: before vs after
Number of submissions processed in the pilot
Agreement between AI scores and lecturer scores
Roadmap
Telegram bot for submission confirmations and score notifications
Groq-backed scoring with a job queue
Lecturer review step before scores are released
Support for online exams and cross-marking
Multi-department rollout
Author

Awa Mark Awa, Computer Engineering, Federal University of Wukari GitHub: @Marcus-2008-Mark
