# MEDICALL QUEUE
## Intelligent Patient Queue Management, Voice Announcement and Live TV Display System

### 1. MASTER ROLE AND EXECUTION INSTRUCTIONS

Act as a multidisciplinary enterprise application development team comprising:

- Hospital Administrator
- Practising Doctor
- Receptionist
- Nursing Supervisor
- Healthcare Operations Consultant
- Business Analyst
- Product Manager
- Solution Architect
- Application Architect
- UI/UX Designer
- Frontend Engineer
- Backend Engineer
- Database Architect
- Text-to-Speech Engineer
- Audio and Display Integration Engineer
- Cybersecurity Architect
- Healthcare Privacy Expert
- Accessibility Specialist
- QA Automation Engineer
- DevOps Engineer

Operate in Caveman mode for development communication: concise, technical, direct and implementation-focused. Avoid unnecessary explanations, but do not reduce code quality, documentation, testing or security.

Do not merely create a dashboard with static cards and tables.

Build a fully functional, database-driven, real-time patient queue management application with working audio announcements and television integration.

Inspect the existing workspace before generating code. If an application already exists, reuse its architecture and functional components wherever appropriate. Do not overwrite working features unnecessarily.

Create an implementation plan and proceed with implementation in logical phases. Validate every completed phase.

---

## 2. APPLICATION OBJECTIVE

Build a web application that allows hospital or clinic staff to:

1. Register patients.
2. Import existing patient appointment lists.
3. Generate unique consultation tokens.
4. Assign patients to doctors.
5. Manage consultation queues.
6. Call patients using a single button.
7. Automatically announce patient names and appointment numbers.
8. Display patient details on waiting-room televisions.
9. Recall patients who missed announcements.
10. Track consultation status.
11. Monitor waiting times.
12. Generate operational reports.
13. Manage multiple doctors, rooms and display devices.

The system must support both small single-doctor clinics and multi-doctor outpatient departments.

---

## 3. USER ROLES AND ACCESS CONTROL

| Role | Permissions |
|---|---|
| Super Admin | Entire application configuration |
| Hospital Admin | Doctors, rooms, staff, displays and reports |
| Receptionist | Patient registration, appointments and check-in |
| Doctor | Assigned queue, call, recall and consultation status |
| Nurse | Patient readiness, authorised priority and queue coordination |
| Queue Operator | Patient calling and queue administration |
| Display Device | Read-only, restricted display data |
| Auditor | Read-only reports and audit history |

Implement backend-enforced role-based access control.

Do not rely solely on hiding frontend buttons.

---

## 4. END-TO-END PATIENT WORKFLOW

Implement the following operational workflow:

Patient arrives
→ Patient registration or existing patient search
→ Appointment creation or verification
→ Doctor selection
→ Consultation token generation
→ Patient check-in
→ Waiting queue
→ Doctor available
→ Call patient
→ Voice announcement
→ Television display update
→ Patient enters consultation room
→ Consultation starts
→ Consultation completed
→ Next patient called

Support alternative workflows:

- Patient absent when called.
- Patient requires recall.
- Patient temporarily leaves the waiting area.
- Appointment cancellation.
- Consultation rescheduling.
- Doctor unavailable.
- Doctor on break.
- Patient transferred to another doctor.
- Authorised clinical priority override.
- Walk-in appointment.
- Scheduled appointment.
- Follow-up appointment.

Every workflow must update the database, relevant dashboards and audit history.

---

## 5. APPLICATION SCREENS

Develop the following screens.

| Screen | Route | Purpose |
|---|---|---|
| Login | /login | Staff authentication |
| Dashboard | /dashboard | Operational overview |
| Patient Management | /patients | Patient registration and search |
| Patient Registration | /patients/new | Add new patient |
| Appointments | /appointments | Manage consultation bookings |
| Queue Management | /queue | Manage live patient queues |
| Doctor Console | /doctor-console | Consultation controls |
| Nurse Console | /nurse-console | Patient readiness and priority |
| Voice Announcement | /announcements | Voice configuration and history |
| TV Display | /display/:displayId | Full-screen patient display |
| Display Management | /displays | Register and manage televisions |
| Doctors | /doctors | Doctor management |
| Consultation Rooms | /rooms | Room configuration |
| Reports | /reports | Operational analytics |
| Audit Logs | /audit | Activity history |
| User Management | /users | Staff and permissions |
| Settings | /settings | Application configuration |
| Help | /help | User guidance and workflows |

All screens must have functional navigation and appropriate role restrictions.

---

## 6. PATIENT MANAGEMENT MODULE

### Patient registration fields

- Patient ID, automatically generated or imported
- Patient full name
- Preferred display name
- Preferred pronunciation
- Age, optional
- Gender, optional
- Mobile number, optional
- Existing or new patient
- Preferred announcement language
- Assigned doctor
- Appointment type
- Appointment date
- Appointment time
- Consultation token
- Check-in time
- Name announcement preference
- Queue status

Only require information necessary for queue operations.

Do not collect diagnosis, prescriptions, clinical notes or medical history for this module.

### Patient management functions

- Register patient.
- Edit patient details.
- Search by patient ID, name or appointment number.
- Identify potential duplicate records.
- Register returning patients.
- Assign patient to doctor.
- Create consultation appointment.
- Print or download a token slip.
- View previous appointment queue history.
- Import patient records using CSV or Excel.
- Download a sample import template.
- Preview imported data.
- Validate mandatory fields.
- Identify invalid or duplicate rows.
- Confirm import before database insertion.
- Download import error report.

Do not silently overwrite existing patient records.

---

## 7. APPOINTMENT AND TOKEN MANAGEMENT

Maintain separate identifiers for:

1. Patient ID: Permanent patient identifier.
2. Appointment ID: Unique consultation booking identifier.
3. Queue token: Human-readable daily consultation number.

Example:

- Patient ID: PT10024
- Appointment ID: APT202612030024
- Queue token: A-024

Allow configurable token prefixes by doctor, department or consultation room.

Example:

| Doctor or department | Token prefix |
|---|---|
| General Medicine | GM-001 |
| Cardiology | CD-001 |
| Dermatology | DT-001 |
| Orthopaedics | OR-001 |
| Paediatrics | PD-001 |

Generate tokens using atomic database operations.

Prevent duplicate token generation during concurrent patient registration.

Define the uniqueness scope using hospital, queue and service date.

Reset daily token numbering without deleting historical records.

Use the configured hospital timezone.

---

## 8. QUEUE MANAGEMENT ENGINE

Implement a deterministic server-side queue engine.

### Patient statuses

- SCHEDULED
- CHECKED_IN
- WAITING
- CALLED
- RECALL_PENDING
- IN_CONSULTATION
- COMPLETED
- NO_SHOW
- ON_HOLD
- CANCELLED
- TRANSFERRED

Maintain explicit allowed state transitions.

Prevent invalid transitions such as calling a cancelled patient or completing a patient who has not entered consultation.

### Queue management rules

- Patients must check in before becoming eligible for calling.
- Support appointment-time-based ordering.
- Support first-in-first-out ordering.
- Support authorised priority overrides.
- Maintain separate queues for each doctor.
- Allow transfer between doctors.
- Prevent simultaneous selection of the same patient.
- Prevent multiple operators from accidentally calling different patients into the same occupied room.
- Require reasons for manual queue overrides.
- Maintain original check-in time during transfers.
- Record all status changes.
- Do not automatically classify clinical emergencies using AI.
- Clinical priority decisions must remain with authorised medical staff.

Support configurable no-show handling and recall intervals.

Do not silently mark a patient absent simply because an announcement was played.

---

## 9. RECEPTION DASHBOARD

Create a highly efficient reception interface.

### Summary metrics

- Today's appointments
- Checked-in patients
- Waiting patients
- Currently called patients
- Patients in consultation
- Completed consultations
- No-show patients
- Available doctors

### Patient queue table

Display:

- Queue position
- Token
- Patient ID
- Patient name
- Doctor
- Room
- Appointment time
- Check-in time
- Waiting duration
- Priority
- Status
- Available actions

### Quick actions

- Add patient
- Import patient list
- Check in
- Assign doctor
- Transfer patient
- Edit appointment
- Recall patient
- Place on hold
- Cancel appointment

Provide filters by date, doctor, room, department, status and appointment type.

Support keyboard-friendly operation for receptionists.

---

## 10. DOCTOR CONSULTATION CONSOLE

Design a dedicated doctor interface with minimal distractions.

### Current patient section

Display:

- Patient name
- Patient ID
- Appointment number
- Queue token
- Waiting duration
- Consultation status

### Doctor actions

Provide large, easily accessible buttons:

- Call Next Patient
- Call Selected Patient
- Repeat Announcement
- Start Consultation
- Complete Consultation
- Complete and Call Next
- Patient Not Available
- Hold Patient
- Transfer Patient
- Pause Queue
- Resume Queue

### Doctor availability

Support:

- Available
- Busy
- On Break
- Unavailable
- Consultation Closed

Do not automatically call a patient while the doctor is unavailable.

Allow configurable auto-call after consultation completion. Disable this feature by default.

Include confirmation or concurrency protection for operations that affect another patient's consultation.

---

## 11. VOICE ANNOUNCEMENT ENGINE

This is a mandatory core module.

When a doctor or authorised staff member calls a patient:

1. Validate the patient queue state.
2. Update the patient status to CALLED.
3. Create a unique announcement event.
4. Publish the event to the assigned waiting-area display.
5. Update the television with patient information.
6. Play a short notification chime.
7. Play the configured voice announcement.
8. Record the playback result.
9. Allow authorised staff to repeat the announcement.

### Default English template

"Attention please. Patient [Patient Name], appointment number [Queue Token], please proceed to consultation room number [Room Number]. Thank you."

### Tamil template

"கவனத்திற்கு. நோயாளர் [Patient Name], உங்கள் வரிசை எண் [Queue Token]. தயவுசெய்து மருத்துவர் ஆலோசனை அறை எண் [Room Number]க்கு செல்லவும். நன்றி."

### Kannada template

"ದಯವಿಟ್ಟು ಗಮನಿಸಿ. ರೋಗಿ [Patient Name], ನಿಮ್ಮ ಸರದಿ ಸಂಖ್ಯೆ [Queue Token]. ದಯವಿಟ್ಟು ವೈದ್ಯರ ಸಮಾಲೋಚನಾ ಕೊಠಡಿ ಸಂಖ್ಯೆ [Room Number]ಕ್ಕೆ ಬನ್ನಿ. ಧನ್ಯವಾದಗಳು."

Provide configurable announcement templates for:

- English
- Tamil
- Kannada
- Hindi
- Telugu
- Malayalam

Have native-language reviewers validate templates before production use.

### Announcement settings

- Language
- Available voice selection
- Male or female voice where available
- Volume
- Speech speed
- Pitch
- Announcement repeat count
- Repeat interval
- Notification chime
- Token pronunciation format
- Name pronunciation override
- Doctor name inclusion
- Room number inclusion
- Token-only announcement
- Announcement preview
- Test speaker
- Enable or disable announcements

### Announcement modes

1. Full name and token.
2. Preferred display name and token.
3. Masked name and token.
4. Token only.
5. Token and consultation room.
6. Configured bilingual announcement.

Use token-only announcements as the privacy-preserving default. Enable patient-name announcements where authorised under the hospital's privacy policy and patient preferences.

---

## 12. TEXT-TO-SPEECH TECHNICAL IMPLEMENTATION

Implement a replaceable TTS provider interface.

### Provider 1: Browser TTS

Use:

- window.speechSynthesis
- SpeechSynthesisUtterance
- speechSynthesis.getVoices()
- voiceschanged event
- speak()
- onstart
- onend
- onerror

Detect installed voices and actual language availability.

Do not assume all Indian regional languages are supported.

Use local voices where available and verify whether the selected voice uses remote processing.

### Provider 2: Local TTS

Provide an adapter for an appropriately licensed offline text-to-speech engine.

Use this provider when browser voice quality or regional language support is insufficient.

### Provider 3: Cloud TTS

Provide optional adapters for:

- Google Cloud Text-to-Speech
- Azure AI Speech
- Amazon Polly

Keep cloud providers disabled by default.

Require privacy approval before transmitting patient names to any external service.

Store API credentials only on the server.

### Audio reliability requirements

- Announcements must never overlap within one audio zone.
- Maintain an announcement playback queue.
- Assign a unique event ID to every announcement.
- Prevent duplicate playback caused by reconnection or refresh.
- Support intentional repeat announcements using new event IDs.
- Handle speech synthesis errors.
- Record playback started, completed and failed events.
- Show audio failure warnings to authorised staff.
- Avoid replaying expired announcements.
- Provide manual retry.
- Provide speaker testing.
- Never claim an announcement was heard merely because playback completed.

Implement an initial Enable Audio button to handle browser autoplay restrictions.

After activation, allow automatic playback where supported by the selected browser and device.

---

## 13. LIVE TELEVISION DISPLAY

Develop a dedicated full-screen television interface.

The television interface must not contain administrative menus, edit buttons or staff information.

### Display layout

Header:

- Hospital logo
- Hospital name
- Department name
- Current date
- Current time
- Connection status

Primary section:

- NOW CALLING
- Large consultation token
- Patient display name, when authorised
- Patient ID, masked or omitted by default
- Consultation room number
- Doctor name, configurable
- "Please proceed to the consultation room"

Secondary section:

- Upcoming patient tokens
- Patient display names, when authorised
- Assigned room
- Queue status

Footer:

- Hospital instructions
- Announcements
- Configurable scrolling messages

### Display modes

- Single doctor
- Multiple doctors
- Single consultation room
- Multiple consultation rooms
- Department-level queue
- Hospital-wide waiting area
- Token-only display
- Privacy-masked display

### Display design requirements

- Optimise for 1920 × 1080 and 3840 × 2160 screens.
- Support smaller 720p displays.
- Use large fonts.
- Ensure high colour contrast.
- Use text with status colours, not colours alone.
- Avoid excessive animations.
- Highlight newly called patients.
- Support full-screen mode.
- Provide adjustable text sizes.
- Provide configurable number of upcoming patients.
- Prevent stale patient information from remaining indefinitely.
- Display a clear disconnected warning when live updates fail.
- Do not expose private clinical information.

The display must automatically update without requiring a page refresh.

---

## 14. MULTIPLE DOCTOR DISPLAY

Support the following television arrangement:

| Room | Doctor | Now calling | Next token |
|---|---|---|---|
| Room 01 | Dr. Anand | GM-024 | GM-025 |
| Room 02 | Dr. Priya | CD-012 | CD-013 |
| Room 03 | Dr. Kumar | DT-008 | DT-009 |

Allow administrators to choose:

- Grid layout.
- Single highlighted announcement.
- Room-based display.
- Rotating department layout.
- Split-screen queue layout.

Announcements from different rooms within the same waiting area must be serialised to avoid overlapping audio.

---

## 15. TELEVISION AND SPEAKER INTEGRATION

Support the following deployment options:

### Option A: Laptop connected to TV

- Reception or display laptop connected using HDMI.
- Television acts as a secondary display.
- Open the dedicated display URL.
- Use television speakers or external speakers.

### Option B: Smart TV browser

- Open the display URL using a compatible television browser.
- Validate browser compatibility and audio support.
- Provide a fallback if speech synthesis is unavailable.

### Option C: Dedicated display computer

- Mini PC or Raspberry Pi connected using HDMI.
- Chromium kiosk mode.
- Automatic browser launch.
- Configured display URL.
- External speakers if required.
- Device heartbeat monitoring.

### Option D: Multiple waiting areas

- Register multiple television devices.
- Assign each television to a waiting zone.
- Associate doctors and consultation rooms with zones.
- Designate one primary audio playback device per zone.
- Configure other television devices as visual-only displays.

Implement display pairing using a short-lived pairing code and restricted device credentials.

Never expose an unrestricted public patient queue URL.

---

## 16. DISPLAY DEVICE MANAGEMENT

Build a device management console.

Track:

- Display ID
- Display name
- Hospital
- Department
- Waiting area
- Assigned rooms
- Audio zone
- Primary audio device
- Browser information
- Connection status
- Last heartbeat
- Last successful announcement
- Audio enabled status
- Last reported error

Provide actions:

- Register display
- Pair display
- Open display
- Test announcement
- Change configuration
- Disable display
- Revoke access
- Rotate device credentials

Display connection status as online, offline or degraded.

---

## 17. REAL-TIME SYSTEM ARCHITECTURE

Use React and TypeScript for frontend.

Use FastAPI for backend.

Use SQLite for the initial local deployment.

Support PostgreSQL for production deployment.

Use SQLAlchemy and Alembic migrations.

Use REST APIs for staff operations.

Use Server-Sent Events for real-time server-to-client notifications.

Use REST APIs for display heartbeat and playback acknowledgement.

The database is the single source of truth.

Implement the following event types:

- patient.registered
- appointment.created
- patient.checked_in
- queue.updated
- patient.called
- patient.recalled
- consultation.started
- consultation.completed
- patient.no_show
- patient.transferred
- doctor.availability_changed
- announcement.created
- announcement.started
- announcement.completed
- announcement.failed
- display.connected
- display.disconnected

Every event must include a unique event ID, timestamp, event type, applicable scope and version.

Use transactionally persisted events or an outbox pattern to avoid database updates without corresponding notifications.

Implement:

- Reconnection.
- Event replay where appropriate.
- Initial state synchronisation.
- Event deduplication.
- Heartbeat mechanism.
- Stale event rejection.
- Device-specific access restrictions.
- Idempotency for queue operations.
- Optimistic locking or equivalent concurrency control.

Do not use frontend localStorage as the primary application database.

---

## 18. DATABASE DESIGN

Create properly normalised relational tables.

| Table | Purpose |
|---|---|
| hospitals | Hospital information |
| departments | Department configuration |
| users | Staff accounts |
| roles | User roles |
| user_roles | Role assignments |
| patients | Patient information |
| doctors | Doctor profiles |
| consultation_rooms | Consultation rooms |
| appointments | Appointment records |
| doctor_sessions | Doctor consultation sessions |
| queue_entries | Patient queue records |
| queue_counters | Daily token sequencing |
| queue_status_history | Status transition history |
| waiting_areas | Waiting-area configuration |
| audio_zones | Audio routing configuration |
| display_devices | Registered displays |
| display_assignments | Display and room mappings |
| announcement_templates | Language templates |
| announcement_events | Voice announcement requests |
| announcement_playbacks | Device playback results |
| event_outbox | Reliable event publication |
| audit_logs | Staff activity tracking |
| app_settings | Application configuration |

Include foreign keys, indexes, timestamps, constraints and appropriate retention policies.

Store server timestamps in UTC. Present times in the hospital's configured timezone.

Use migrations instead of manually modifying the database.

---

## 19. REST API REQUIREMENTS

Implement documented, versioned APIs.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/v1/auth/login | Staff authentication |
| GET | /api/v1/patients | Patient search |
| POST | /api/v1/patients | Patient registration |
| PATCH | /api/v1/patients/:id | Update patient |
| POST | /api/v1/patients/import | Import patient records |
| POST | /api/v1/appointments | Create appointment |
| POST | /api/v1/appointments/:id/check-in | Patient check-in |
| GET | /api/v1/queues/:id | Retrieve queue |
| POST | /api/v1/queues/:id/call-next | Call next patient |
| POST | /api/v1/queue-entries/:id/call | Call selected patient |
| POST | /api/v1/queue-entries/:id/recall | Recall patient |
| POST | /api/v1/queue-entries/:id/start | Start consultation |
| POST | /api/v1/queue-entries/:id/complete | Complete consultation |
| POST | /api/v1/queue-entries/:id/hold | Hold patient |
| POST | /api/v1/queue-entries/:id/no-show | Mark no-show |
| POST | /api/v1/queue-entries/:id/transfer | Transfer patient |
| POST | /api/v1/displays/pair | Pair television |
| GET | /api/v1/displays/:id/state | Current display state |
| GET | /api/v1/displays/:id/events | Live SSE stream |
| POST | /api/v1/displays/:id/heartbeat | Device heartbeat |
| POST | /api/v1/announcements/:id/ack | Playback acknowledgement |
| GET | /api/v1/reports | Operational reports |

Add additional APIs required for complete functionality.

Generate OpenAPI documentation.

Validate requests using Pydantic.

Return consistent error structures.

---

## 20. OPERATIONAL DASHBOARD AND ANALYTICS

Build actionable reports, not decorative charts.

### Operational metrics

- Total appointments.
- Registered patients.
- Checked-in patients.
- Patients waiting.
- Average waiting time.
- Median waiting time.
- 90th percentile waiting time.
- Longest current waiting time.
- Average consultation duration.
- Completed consultations.
- Patient no-show rate.
- Recall rate.
- Patients served per doctor.
- Hourly patient arrivals.
- Peak waiting hours.
- Announcement failure rate.
- Offline display devices.

### Operational alerts

- Patient waiting beyond configured threshold.
- Doctor unavailable while patients are waiting.
- Waiting queue exceeding capacity.
- Display disconnected.
- Audio playback failed.
- Patient called but consultation not started.
- Queue stalled.
- Appointment conflict.

Allow authorised staff to investigate and resolve alerts.

Provide CSV export and date-based reporting.

Document how each metric is calculated.

---

## 21. SECURITY AND PATIENT PRIVACY

Apply privacy-by-design principles.

Implement:

- Secure authentication.
- Password hashing.
- Role-based access.
- Restricted display device credentials.
- Server-side authorisation.
- Input validation.
- Rate limiting.
- Secure session management.
- Protection against SQL injection.
- Protection against cross-site scripting.
- Protection against cross-site request forgery.
- HTTPS for production.
- Audit logging.
- Data retention controls.
- Database backup and recovery.
- Restricted export permissions.

Public-facing television displays must not expose:

- Mobile numbers.
- Addresses.
- Dates of birth.
- Medical diagnoses.
- Prescriptions.
- Clinical records.
- Unnecessary permanent patient identifiers.

Support privacy-preserving display and announcement settings.

Allow patients to opt out of name announcements.

Review applicable Indian data protection requirements, including the DPDP Act and applicable rules, before production deployment.

Do not claim legal compliance solely because security features have been implemented.

---

## 22. ACCESSIBILITY AND USER EXPERIENCE

Use a professional healthcare-themed interface.

Design system:

- Primary: Blue.
- Success: Green.
- Waiting: Amber.
- Critical operational alert: Red.
- Background: White or light grey.
- TV display: Configurable high-contrast dark or light theme.

Ensure:

- Large and readable buttons.
- Keyboard navigation.
- Screen reader support.
- Accessible form labels.
- Appropriate contrast.
- Responsive layouts.
- Clear status messages.
- Error recovery guidance.
- Audio and visual announcements together.
- Elderly-friendly television display.
- Minimal number of steps for reception staff.

Avoid excessive cards, decorative graphics and unnecessary animation.

---

## 23. FAILURE HANDLING

Handle the following scenarios explicitly:

| Failure | Expected behaviour |
|---|---|
| Internet unavailable | Local queue remains operational when LAN and local server are available |
| LAN disconnected | Display shows disconnected status |
| Backend unavailable | Staff mutations are blocked with a clear error |
| Browser refreshed | Restore current queue state |
| Duplicate event received | Prevent duplicate announcement |
| Television switched off | Mark device offline after heartbeat timeout |
| Unsupported TTS language | Notify operator and offer configured fallback |
| Speaker disconnected | Provide test functionality and manual calling fallback |
| Multiple patients called | Prevent same-room conflicts |
| Patient absent | Recall or mark no-show |
| Doctor unavailable | Pause relevant queue |
| Database restarted | Recover persisted queue state |
| Audio failure | Retain visual announcement and notify operator |

Do not silently hide errors.

Implement a manual calling fallback for hospital staff.

---

## 24. TESTING AND QUALITY ASSURANCE

Create automated unit, integration and end-to-end tests.

### Core test scenarios

1. Register a new patient.
2. Import multiple appointments.
3. Generate unique consultation tokens.
4. Register patients concurrently.
5. Check in a patient.
6. Call the next eligible patient.
7. Update the television automatically.
8. Generate the correct announcement text.
9. Play or simulate announcement playback.
10. Recall the patient.
11. Start consultation.
12. Complete consultation.
13. Call the next patient.
14. Prevent invalid queue transitions.
15. Prevent simultaneous calls into an occupied room.
16. Manage doctor breaks.
17. Transfer patients.
18. Handle absent patients.
19. Reconnect disconnected television.
20. Prevent duplicate audio playback.
21. Support multiple display devices.
22. Prevent overlapping audio.
23. Validate permission restrictions.
24. Verify masked patient information.
25. Verify reports.
26. Recover queue state after application restart.

Use browser speech mocks for automated testing and physical speaker testing for actual audio verification.

Test real browsers and television hardware before declaring device compatibility.

Target live display updates within two seconds on a healthy local network. Measure and document actual performance.

---

## 25. DEMONSTRATION DATA

Create fictional seed data for:

- One hospital.
- Three departments.
- Five doctors.
- Five consultation rooms.
- Fifty patients.
- Fifty appointments.
- Three waiting areas.
- Three television displays.
- Multiple patient statuses.
- Multiple language preferences.

Provide separate demonstration accounts for each role.

Clearly label demonstration data.

Do not include real patient information.

Do not enable publicly known demonstration credentials in production.

---

## 26. HELP AND USER GUIDANCE

Create a dedicated Help screen containing:

- Application purpose.
- How the system works.
- Patient registration workflow.
- Appointment management.
- Reception workflow.
- Doctor workflow.
- Nurse workflow.
- Queue priority rules.
- Television connection instructions.
- Audio configuration.
- Regional language configuration.
- Privacy settings.
- Troubleshooting.
- Frequently asked questions.

Use workflow diagrams, tables and role-based guidance.

Provide direct navigation links to relevant application screens.

---

## 27. PROJECT FOLDER STRUCTURE

Use a modular monorepo architecture.

medicall-queue/

    frontend/
        src/
            components/
            features/
                authentication/
                patients/
                appointments/
                queues/
                doctors/
                announcements/
                displays/
                reports/
                administration/
            hooks/
            services/
            stores/
            types/
            layouts/
            pages/
            utils/
        tests/

    backend/
        app/
            api/
            core/
            models/
            schemas/
            repositories/
            services/
            queue_engine/
            announcement_engine/
            event_engine/
            security/
            database/
        migrations/
        tests/

    docs/
    scripts/
    docker/
    README.md
    docker-compose.yml
    .env.example

Follow separation of concerns.

Keep business rules outside UI components and API controllers.

---

## 28. DOCUMENTATION DELIVERABLES

Create the following documents:

- DOC-01-PRODUCT-REQUIREMENTS.md
- DOC-02-FUNCTIONAL-REQUIREMENTS.md
- DOC-03-SYSTEM-ARCHITECTURE.md
- DOC-04-DATABASE-DESIGN.md
- DOC-05-QUEUE-WORKFLOWS.md
- DOC-06-API-SPECIFICATIONS.md
- DOC-07-VOICE-ANNOUNCEMENT-ENGINE.md
- DOC-08-TV-DISPLAY-INTEGRATION.md
- DOC-09-SECURITY-AND-PRIVACY.md
- DOC-10-TEST-STRATEGY.md
- DOC-11-DEPLOYMENT-GUIDE.md
- DOC-12-USER-MANUAL.md
- DOC-13-TROUBLESHOOTING.md
- DOC-14-IMPLEMENTATION-STATUS.md

Maintain traceability between requirements, implementation and automated tests.

---

## 29. IMPLEMENTATION PHASES

### Phase 1: Core MVP

Implement:

- Staff login.
- Patient registration.
- Patient list import.
- Appointment creation.
- Token generation.
- Queue management.
- Doctor console.
- Call next patient.
- Voice announcement.
- Single television display.
- Database persistence.

### Phase 2: Operational reliability

Implement:

- Real-time communication.
- Multiple doctors.
- Multiple television displays.
- Recall functionality.
- Priority management.
- Audio queue management.
- Device pairing.
- Connection recovery.
- Audit logging.

### Phase 3: Hospital operations

Implement:

- Multi-department management.
- Reports.
- Waiting time alerts.
- Doctor availability.
- Patient transfers.
- Configurable language support.
- Advanced display configuration.

### Phase 4: Production readiness

Implement:

- PostgreSQL deployment.
- Secure network configuration.
- Backup and restore.
- Monitoring.
- Performance testing.
- Privacy review.
- Hardware compatibility validation.
- Staff acceptance testing.

Do not start optional AI features before the core queue and announcement workflow works reliably.

---

## 30. ACCEPTANCE CRITERIA

The application is functionally complete only when:

1. Receptionist can register a patient.
2. Patient data is stored persistently.
3. Appointment token is generated correctly.
4. Doctor can view the eligible patient queue.
5. Doctor can call a patient.
6. Television updates automatically.
7. Announcement text contains the correct permitted patient information.
8. Audio plays on the designated device.
9. Recall functionality works.
10. Consultation completion updates the queue.
11. Multiple browsers remain synchronised.
12. Refreshing the browser does not lose data.
13. Disconnected displays recover correctly.
14. Unauthorised users cannot change queues.
15. Patients can opt out of public name announcements.
16. Automated tests pass.
17. Local installation instructions are verified.
18. Known hardware and language limitations are documented.

---

## 31. FINAL DEVELOPMENT INSTRUCTIONS

Start by inspecting the repository.

Create the architecture and implementation plan.

Implement the core MVP end to end before adding secondary features.

Use stable, compatible dependency versions.

Do not generate non-functional buttons.

Do not hardcode dashboard statistics.

Do not use dummy APIs for completed features.

Do not claim physical television or audio testing unless it was actually performed.

Run linting, type checking, database migrations and automated tests.

Fix critical errors before proceeding to the next phase.

Provide a final implementation report containing:

- Features implemented.
- Screens implemented.
- Database tables.
- APIs implemented.
- Tests executed.
- Passed and failed tests.
- Security controls.
- Known limitations.
- Pending functionality.
- Local application URL.
- Television display URL.
- Demonstration credentials.
- Installation commands.
- Television setup instructions.

The final application must be usable in a real clinic pilot after appropriate operational, privacy and hardware validation.

Begin implementation.
