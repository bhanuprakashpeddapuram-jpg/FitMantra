# 💪 FitMantra – Gym Management System

**FitMantra** is a web-based Gym Management System designed to simplify gym operations and improve the fitness experience for users and administrators.

The application provides features for user authentication, trainer management, membership subscriptions, workout programs, trainer bookings, payment processing, and administrative management.

It is developed using Python Flask and MySQL and deployed on Railway.

## ✨ Features

### 👤 User Features

- User Registration and Login
- Secure User Authentication
- Browse Available Trainers
- Explore Membership Plans
- View Workout Programs
- Book Trainer Sessions
- Reschedule Trainer Bookings
- Membership Management
- Online Payment Integration

### 🛠️ Admin Features

- Admin Dashboard
- View Registered Users
- Manage Trainers
- Manage Membership Plans
- View Payment Records
- Manage Trainer Bookings
- Manage Workout Programs

### 💳 Payment Integration

- Razorpay Payment Gateway
- Test Mode Payment Integration
- Membership Payment Workflow
- Payment Record Management

### 📱 Additional Features

- Responsive Web Design
- MySQL Database Integration
- Cloud Deployment
- HTTPS-enabled Website

## 🛠️ Technologies Used

| Technology   | Purpose                       |
| ------------ | ----------------------------- |
| Python       | Backend Programming           |
| Flask        | Web Framework                 |
| HTML5        | Webpage Structure             |
| CSS3         | Styling and Responsive Design |
| JavaScript   | Frontend Interactivity        |
| MySQL        | Database Management           |
| Flask-Mail   | Email Integration             |
| Razorpay     | Payment Gateway               |
| Gunicorn     | Python Application Server     |
| Railway      | Cloud Deployment              |
| Git & GitHub | Version Control               |

## 🗄️ Database Structure

The application uses MySQL to store and manage its data.

Main database tables:

- `users` – User account information
- `trainers` – Trainer details
- `membership_plans` – Available membership subscriptions
- `user_memberships` – User membership records
- `payments` – Payment transactions
- `trainer_bookings` – Trainer booking information
- `booking_reschedule_requests` – Booking reschedule requests
- `workout_programs` – Available workout programs

## 🚀 Live Deployment

FitMantra is deployed using **Railway**.

🌐 **Live Website:** [https://fitmantra-production.up.railway.app/](https://fitmantra-production.up.railway.app/)

**Deployment Configuration:**

- Hosting: Railway
- Backend Server: Gunicorn
- Database: Railway MySQL
- Application: Python Flask

## 💻 Installation and Setup

Follow these steps to run FitMantra locally.

### 1. Clone the Repository

```bash
git clone https://github.com/bhanuprakashpeddapuram-jpg/FitMantra.git
```

### 2. Navigate to the Project Directory

```bash
cd FitMantra
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Virtual Environment

**Windows:**

```bash
venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Create a `.env` file in the project directory and configure the required settings.

```env
SECRET_KEY=your_secret_key

DB_HOST=localhost
DB_USER=your_mysql_username
DB_PASSWORD=your_mysql_password
DB_NAME=fitmantra_db
```

Add other required email and Razorpay configuration variables according to your application settings.

**Important:** Never upload your `.env` file or private credentials to GitHub.

### 7. Run the Application

```bash
python app.py
```

Open your browser:

```text
http://127.0.0.1:5000/
```

## 🔐 Security

- Keep database credentials private.
- Store secret keys in environment variables.
- Do not expose payment gateway secret keys.
- Use HTTPS for deployed applications.
- Verify payment signatures before activating memberships in production.

## 📸 Project Preview

Visit the live website to explore the application's interface and features.

🌐 [https://fitmantra-production.up.railway.app/](https://fitmantra-production.up.railway.app/)

## 🔮 Future Enhancements

- Email Notifications
- Advanced Admin Analytics
- Trainer Availability Calendar
- Membership Renewal Reminders
- Fitness Progress Tracking
- Workout Recommendations
- Enhanced Payment and Transaction Management

## 👨‍💻 Developer

**Bhanu Prakash Peddapuram**

Computer Science Engineering Student

- GitHub: [bhanuprakashpeddapuram-jpg](https://github.com/bhanuprakashpeddapuram-jpg)
- LinkedIn: [Connect with me](https://www.linkedin.com/in/peddapuram-bhanu-prakash-704a36334)

## ⭐ Support

If you find this project interesting, consider giving this repository a ⭐ on GitHub.

---

\<p align="center">
&#x20; \*\*Made with ❤️ by Bhanu Prakash\*\*
\</p>

\<p align="center">
&#x20; 💪 FitMantra – Your Fitness, Your Journey!
\</p>
