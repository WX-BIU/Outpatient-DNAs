# DNA Predict

# import the needed libraries for the analysis
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.ensemble import RandomForestClassifier

df = pd.read_excel(r'dnaData.xlsx')
#df = df.sample(2000) # for testing

# printing columns to verify data
print(df.columns)


X_categorical = df[['Gender', 'Ethnicity', 'dnaDay', 'Specialty']]
X_numerical = df[['opaAge', 'dnaHour']]

# one-hot encoding of categorical variables - allows libraries to read and analyse accrodingly
X_categorical_encoded = pd.get_dummies(X_categorical, drop_first=True)

# combine numerical and encoded categorical variables
X = pd.concat([X_numerical, X_categorical_encoded], axis=1)
y = df['attendDNA']

# splitting the data into training and testing sets - 80/20 split
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# logistic regression model with balanced class weight
model = LogisticRegression(class_weight='balanced')

# train the model on the training set
model.fit(X_train, y_train)

# predictions on the testing set
y_pred = model.predict(X_test)

# confusion matrix and classification report to guage the model's output in terms of accuracy
print("Confusion Matrix:\n", confusion_matrix(y_test, y_pred))
print("\nClassification Report:\n", classification_report(y_test, y_pred))

# visualise the confusion and classfcation
conf_matrix = confusion_matrix(y_test, y_pred)

plt.figure(figsize=(10, 8))  # Adjust the figure size as needed
sns.heatmap(conf_matrix, annot=True, fmt='d', cmap='Blues', xticklabels=['0', '1'], yticklabels=['0', '1'], square=True, annot_kws={"size": 12})
plt.xlabel('Predicted')
plt.ylabel('Actual')
plt.title('Confusion Matrix')
plt.show()

########################################################################################
# Random Forest
########################################################################################

# random forest classifier with weighting
rf_model = RandomForestClassifier(class_weight='balanced', random_state=42)

# train model
rf_model.fit(X_train, y_train)

# predict on the test set
y_pred_rf = rf_model.predict(X_test)

# confusion matrix and classification report to guage the model's output in terms of accuracy
print("Classification Report:")
print(classification_report(y_test, y_pred_rf, target_names=['attended', 'did not attend']))

print("Confusion Matrix:")
print(confusion_matrix(y_test, y_pred_rf))

feature_names = X.columns.tolist()

importance = rf_model.feature_importances_
# summarise feature importance
for i, v in enumerate(importance):
    print('Feature: %s, Score: %.5f' % (feature_names[i], v))

# plot feature importance
plt.bar(feature_names, importance)
plt.xlabel('Feature')
plt.ylabel('Importance Score')
plt.title('Feature Importances')
plt.xticks(rotation=45)  # Rotate x-axis labels for better readability
plt.show()