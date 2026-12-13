\# RestoFeed – Food Donation \& Distribution Platform



RestoFeed is a role-based food donation and distribution platform designed to connect food donors, NGOs, and delivery partners to simplify food redistribution and reduce food wastage.



The platform provides a centralized system where donors can list surplus food, NGOs can request donations, delivery partners can manage deliveries, and administrators can oversee platform activities.



\## Key Features



\### 1. Donor

\- Register and access the donor dashboard.

\- Post available food donations.

\- Manage donation information.

\- Track donation requests.



\### 2. NGO

\- Access available food donations.

\- Request food donations.

\- Manage incoming and accepted requests.



\### 3. Delivery Partner (Vendor)

\- Register as a delivery partner.

\- Access assigned deliveries.

\- Update delivery status.

\- Manage pickup and delivery activities.



\### 4. Admin

\- Manage platform users and approvals.

\- Review donation requests.

\- Accept or decline requests.

\- Assign approved delivery partners.

\- Monitor platform activities.



\## Technology Stack



| Component | Technology |

|---|---|

| Frontend | React.js |

| Frontend tooling | Vite |

| Backend | Python, FastAPI |

| Database | PostgreSQL |

| ORM | SQLAlchemy |

| Authentication | JWT |

| Password Security | Argon2 |

| API | REST API |



\## Project Architecture



RestoFeed follows a frontend-backend architecture:



\- \*\*Frontend:\*\* React application providing role-specific interfaces.

\- \*\*Backend:\*\* FastAPI handling authentication, business logic and API requests.

\- \*\*Database:\*\* PostgreSQL storing application data.

\- \*\*ORM:\*\* SQLAlchemy managing database operations.



\## Project Structure



```text

RestoFeed/

│

├── backend/

│   ├── main.py

│   ├── auth.py

│   ├── database.py

│   ├── models.py

│   ├── schemas.py

│   ├── security.py

│   ├── create\_tables.py

│   └── requirements.txt

│

├── frontend/

│   ├── public/

│   ├── src/

│   ├── index.html

│   ├── package.json

│   └── vite.config.js

│

├── .gitignore

└── README.md

```



\## Installation and Setup



\### Prerequisites

\- Python

\- Node.js and npm

\- PostgreSQL



\### 1. Clone the repository



```bash

git clone https://github.com/ishmeetkours/RestoFeed.git

cd RestoFeed

```



\### 2. Set up the backend



```bash

cd backend

python -m venv venv

```



Activate the virtual environment on Windows:



```bash

venv\\Scripts\\activate

```



Install dependencies:



```bash

pip install -r requirements.txt

```



Create a `.env` file inside the backend folder and configure your PostgreSQL connection:



```env

DATABASE\_URL=postgresql+psycopg://username:password@localhost:5432/restofeed

```



Replace the placeholder credentials with your own local PostgreSQL configuration.



Start the backend:



```bash

uvicorn main:app --reload

```



\### 3. Set up the frontend



Open another terminal:



```bash

cd RestoFeed/frontend

npm install

npm run dev

```



Open the local development URL displayed by Vite in your browser.



\### 4. API Documentation



FastAPI provides interactive API documentation at:



```text

http://127.0.0.1:8000/docs

```



\## Application Workflow



1\. Users register with their respective roles.

2\. Administrators review and approve registrations.

3\. Donors publish available food donations.

4\. NGOs browse and request donations.

5\. Administrators review requests and assign approved delivery partners.

6\. Delivery partners update pickup and delivery statuses.



\## Security



\- JWT-based authentication.

\- Password hashing using Argon2.

\- Environment variables for database configuration.

\- Role-based access and approval workflow.

\- Sensitive credentials excluded from version control.

## Application Screenshots

### Home Page
![Home](screenshots/Home.png)

### Admin Dashboard
![Admin](screenshots/Admin.png)

### Donor Dashboard
![Donor](screenshots/Donor.png)

### NGO Dashboard
![NGO](screenshots/NGO.png)

### Vendor Dashboard
![Vendor](screenshots/Vendor.png)



\## Future Enhancements



\- Real-time donation notifications.

\- Geolocation-based NGO and donor matching.

\- Analytics dashboard for donation statistics.

\- Improved delivery tracking.

\- Food waste reduction reports.



\## Project Information



\*\*Project Name:\*\* RestoFeed



\*\*Category:\*\* Full-Stack Web Application



\*\*Developer:\*\* Ishmeet Kour



\*\*GitHub Repository:\*\* https://github.com/ishmeetkours/RestoFeed



\---



\*RestoFeed aims to make surplus food redistribution more organized, accessible, and efficient through technology.\*

