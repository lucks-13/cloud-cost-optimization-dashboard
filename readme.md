# Cloud Cost optimization Dashboard

Hello everyone! this my multi cloud and cost optimization dashboard project which is builded to track, analyze and optimize aws, azure, gcp and kubernetes in one place

# What my project does
its a monitoring and optimization dashboard that normalizes billing data across aws, azure and gcp, it also tracks kubernetes pod costs, flags idle and oversized resources, detects spending anomalies and forecasts the next 30 day spending

i have created this project as modular so if you connect them with your api key it can access your project data and stores in your online db else it also can work on local storage if db is not present.

# How to run this online

Front-end { any one can use in public }
```
https://cloud-cost-optimization-dashboard-lucks.vercel.app/ 
```
Back-end { sample deployment, also add postgresql in render and connect them to the backend + also add OWNER_API_KEY { as key in env } value as anything consider it as password for admin access }
```
https://cloud-cost-dashboard-api.onrender.com
```

Refer this image for reference

![alt text](frontend/asset/image.png)

API Key (Owner / Viewer) = password you entered in the env page while deploying backend, also add all the api keys for which you have to monitor while deploying the backend

# How to run this project locally
```
git clone https://github.com/lucks-13/cloud-cost-optimization-dashboard.git
cd cloud-cost-optimization-dashboard
pip install -r requirements.txt
```

# To Run the Backend and Dashboard
```
uvicorn dashboard.fastapi_app:app --reload --port 8050
```

you can also use
```
python dashboard/server.py
python dashboard/report.py
```

# To run database migrations
```
alembic upgrade head
```

# Key features and Endpoints

```
GET /api/dashboard
GET /api/dashboard?provider=aws
```
It supports aws, azure and gcp filtering + optional x-user-db-url and x-user-api-key headers

```
POST /api/records
DELETE /api/records/{record_id}
```
This is used to add or delete cost records

```
GET /api/export.csv
GET /api/export.csv?provider=aws
```
To download a csv report of matching cost records

```
GET /health
GET /metrics
```
This gives health status and cost / idle / kubernetes metrics

# what i have learned

* normalizing muti cloud billing schemas into a unified model
* building rest api with fast api, pydantic validation, cors and sqlalchemy with alembic migrations
* implementing idle resource detection, rightsizing savingestimates, daily spend anomaly detection and forcasting

# Ai Disclosure

used AI alot this a very complicated project so technically i cannot build them without using ai { here ai means chatgpt, gemini, claude not ai agent like claude code, codex } so i use ai as learning

the styling and some insider files like vercel , .yml , dockerfile etc. files are ai generated

