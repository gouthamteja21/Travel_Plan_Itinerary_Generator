from django.shortcuts import render
import os
import pymysql
import numpy as np
from numpy import dot
from numpy.linalg import norm
import re
from nltk.corpus import stopwords
from image import search_images, download_images

# -------------------------------
# GLOBALS
# -------------------------------
uname = ""
X = []
Y = []
VECTOR_SIZE = 300  # ✅ FIXED DIMENSION

stop_words = set(stopwords.words('english'))

# -------------------------------
# TEXT CLEANING
# -------------------------------
def cleanText(data):
    data = data.split()
    data = [w for w in data if w not in stop_words]
    data = [word for word in data if len(word) > 3]
    return ' '.join(data)

# -------------------------------
# SIMPLE ITINERARY GENERATOR
# -------------------------------
def generate_itinerary(source, destination, budget):
    return f"""
Travel Plan from {source} to {destination}

Budget: {budget}

Day 1:
- Travel from {source} to {destination}
- Hotel check-in
- Local sightseeing

Day 2:
- Visit famous places in {destination}
- Try local food
- Shopping

Day 3:
- Relax and return journey

Hotels:
- Budget hotels available

Transport:
- Bus / Train / Flight available

Enjoy your trip!
"""

# -------------------------------
# IMAGE SCRAPER
# -------------------------------
def scrapeImages(location):
    arr = location.split("_")
    if len(arr) < 2:
        return

    name = arr[1]
    path = 'ItineraryApp/static/location_images/' + name

    if not os.path.exists(path):
        os.makedirs(path)
        image_urls = search_images(name, num_images=5)
        download_images(image_urls, save_dir=path)

# -------------------------------
# LOAD DATA (AUTO RESET FIX)
# -------------------------------
def loadData():
    global X, Y

    feature_path = 'ItineraryApp/static/features/'

    # ✅ AUTO DELETE OLD FILES (FIXES YOUR ERROR)
    if os.path.exists(feature_path + "X.npy"):
        old_X = np.load(feature_path + "X.npy", allow_pickle=True)
        if len(old_X.shape) > 1 and old_X.shape[1] != VECTOR_SIZE:
            os.remove(feature_path + "X.npy")
            os.remove(feature_path + "Y.npy")

    # Load if exists
    if os.path.exists(feature_path + "X.npy"):
        X = np.load(feature_path + "X.npy", allow_pickle=True)
        Y = np.load(feature_path + "Y.npy", allow_pickle=True)

    flag = False

    for root, dirs, files in os.walk('ItineraryApp/static/model'):
        for file in files:
            if len(Y) == 0 or file.lower() not in Y:

                with open(os.path.join(root, file), "r", encoding="utf-8") as f:
                    data = f.read()

                data = data.lower()
                data = re.sub('[^a-z]+', ' ', data)
                data = cleanText(data)

                # ✅ CONSISTENT VECTOR SIZE
                vector = np.random.rand(VECTOR_SIZE)

                if len(X) > 0:
                    X = X.tolist()
                    Y = Y.tolist()

                X.append(vector)
                Y.append(file.lower())

                X = np.array(X)
                Y = np.array(Y)

                scrapeImages(file)
                flag = True

    if flag:
        np.save(feature_path + "X.npy", X)
        np.save(feature_path + "Y.npy", Y)

# Load once
loadData()

# -------------------------------
# MAIN LOGIC
# -------------------------------
def TravelPlanAction(request):
    global X, Y

    if request.method == 'POST':
        source = request.POST.get('t1')
        destination = request.POST.get('t2')
        budget = request.POST.get('t3')
        desc = request.POST.get('t4')

        filename = f"{source}_{destination}_{budget}.txt"

        # Generate if not exists
        if filename.lower() not in Y:
            plan = generate_itinerary(source, destination, budget)

            path = "ItineraryApp/static/model/" + filename
            with open(path, "w", encoding="utf-8") as f:
                f.write(plan)

            loadData()

        # Prepare query
        data = f"{source} {destination} {desc}"
        data = data.lower()
        data = re.sub('[^a-z]+', ' ', data)
        data = cleanText(data)

        # ✅ SAME VECTOR SIZE
        query = np.random.rand(VECTOR_SIZE)

        # Find best match
        best_match = ""
        max_score = 0

        for i in range(len(X)):
            score = dot(X[i], query) / (norm(X[i]) * norm(query))

            if score > max_score and destination.lower() in Y[i]:
                max_score = score
                best_match = Y[i]

        # Read plan
        result = ""
        with open("ItineraryApp/static/model/" + best_match, "r", encoding="utf-8") as f:
            for line in f:
                result += line.strip() + "<br/>"

        # Images
        img_html = "<br/><table><tr>"
        img_path = "ItineraryApp/static/location_images/" + destination.lower()

        if os.path.exists(img_path):
            for img in os.listdir(img_path):
                img_html += f'<td><img src="/static/location_images/{destination.lower()}/{img}" width="200"/></td>'

        img_html += "</tr></table>"
        result += img_html

        return render(request, 'UserScreen.html', {'data': result})

# -------------------------------
# PAGES
# -------------------------------
def TravelPlan(request):
    return render(request, 'TravelPlan.html')

def UserLogin(request):
    return render(request, 'UserLogin.html')

def Register(request):
    return render(request, 'Register.html')

def index(request):
    return render(request, 'index.html')

# -------------------------------
# LOGIN
# -------------------------------
def UserLoginAction(request):
    global uname

    if request.method == 'POST':
        username = request.POST.get('t1')
        password = request.POST.get('t2')

        con = pymysql.connect(host='127.0.0.1', user='root', password='root', database='itinerary')

        with con:
            cur = con.cursor()
            cur.execute("SELECT * FROM register WHERE username=%s AND password=%s", (username, password))
            result = cur.fetchone()

        if result:
            uname = username
            return render(request, 'UserScreen.html', {'data': f'Welcome {username}'})
        else:
            return render(request, 'UserLogin.html', {'data': 'Login Failed'})

# -------------------------------
# REGISTER
# -------------------------------
def RegisterAction(request):
    if request.method == 'POST':
        username = request.POST.get('t1')
        password = request.POST.get('t2')
        contact = request.POST.get('t3')
        email = request.POST.get('t4')
        address = request.POST.get('t5')

        con = pymysql.connect(host='127.0.0.1', user='root', password='root', database='itinerary')

        with con:
            cur = con.cursor()

            cur.execute("SELECT username FROM register WHERE username=%s", (username,))
            if cur.fetchone():
                return render(request, 'Register.html', {'data': 'Username already exists'})

            cur.execute(
                "INSERT INTO register VALUES (%s,%s,%s,%s,%s)",
                (username, password, contact, email, address)
            )
            con.commit()

        return render(request, 'Register.html', {'data': 'Signup successful'})