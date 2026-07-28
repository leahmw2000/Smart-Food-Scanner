# 🍎 Smart Food Scanner: AI-Powered Food Recognition & Dietary Analysis

An AI-powered Streamlit application that analyzes packaged and fresh foods using computer vision, multimodal AI, and trusted nutrition databases. Users can scan a barcode or photograph fresh food to receive personalized dietary recommendations, nutritional information, and AI-generated analysis in **10 supported languages**.

---

## Overview

Many nutrition apps require users to manually search for foods or enter barcode numbers, making the process slow and prone to user error. Smart Food Scanner streamlines this process by allowing users to simply take a picture.

The application uses **two AI-driven workflows**:

- **Packaged Foods:** Google Gemini 2.5 Flash extracts the barcode from an image, then the application searches **USDA FoodData Central** and **Open Food Facts** to retrieve nutritional information.
- **Fresh Foods:** Google Gemini identifies the food directly from the image and provides an estimated nutritional analysis, dietary compatibility, and translated results.

Users can evaluate foods for **Keto**, **Vegan**, and **Weight Loss** diets while receiving results in one of **10 supported languages**, making AI-powered nutrition guidance more accessible.

---

## Features

- AI-powered barcode recognition using Google Gemini 2.5 Flash
- Fresh food identification from images
- Automatic nutrition lookup using USDA FoodData Central and Open Food Facts
- Rule-based diet evaluation for Keto, Vegan, and Weight Loss
- AI-generated nutrition estimates for fresh foods
- **Multilingual analysis and translation into 10 supported languages**
- Per-serving nutrition calculations
- Intelligent fallback between nutrition databases
- Cached API requests for improved performance and reliability

---

## Technologies

- Python
- Streamlit
- Google Gemini 2.5 Flash
- Open Food Facts API
- USDA FoodData Central API
- Pillow
- Requests

---

## Project Workflow

### Packaged Foods

1. User captures a barcode image.
2. Gemini extracts the barcode.
3. The application searches USDA FoodData Central.
4. If necessary, it automatically searches Open Food Facts.
5. Nutrition information is retrieved.
6. Rule-based logic evaluates compatibility with the selected diet.
7. Results are translated into the selected language.

### Fresh Foods

1. User captures an image of fresh food.
2. Gemini identifies the food.
3. Gemini estimates nutritional information.
4. Gemini evaluates compatibility with the selected diet.
5. Results are translated into the selected language.

---

## Installation

Clone the repository

```bash
git clone https://github.com/yourusername/smart-food-scanner.git
```

Install dependencies

```bash
pip install -r requirements.txt
```

Create a `.streamlit/secrets.toml` file using the provided template and add your own Gemini and USDA API keys.

Run the application

```bash
streamlit run food_scanner_app.py
```

---

## Future Improvements

- User accounts and saved scan history
- Additional dietary profiles
- Expanded nutrition database support
- Ingredient-level allergen detection
- Nutrition label OCR
- Meal tracking and recommendations

---

## Technical Report

The complete project report describing the methodology, development process, implementation decisions, testing, and future improvements is included in this repository.