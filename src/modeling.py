"""Stage 4 - Churn prediction and risk segmentation.

Design (leakage-safe):
  * Stratified 80/20 split BEFORE any fitting; the test set is used only for the final report.
  * All preprocessing (scaling, one-hot encoding) lives inside an sklearn Pipeline, so it is fitted
    on training folds only.
  * Hyper-parameters are tuned with 5-fold stratified CV on the TRAINING set (metric: ROC-AUC).
  * Class imbalance (26.5% churn) is handled with class_weight, not by resampling.
  * Dropped features: customerID (identifier), Churn/ChurnFlag (target), TenureGroup and
    AvgMonthlySpend (redundant re-expressions of tenure / charges).
  * Customer risk scores are CALIBRATED, out-of-fold probabilities, so no customer is scored by a
    model that saw their own label.

Run:  python src/modeling.py
"""
import json
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_recall_curve,
                             precision_score, recall_score, roc_auc_score, roc_curve, average_precision_score)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

from config import (CLEAN_PATH, FIG_DIR, TABLE_DIR, SCORED_DIR, MODEL_DIR, RANDOM_STATE,
                    C_CHURNED, C_RETAINED)

sns.set_theme(style="whitegrid")
plt.rcParams.update({"figure.dpi": 110, "axes.titleweight": "bold"})
for d in (FIG_DIR, TABLE_DIR, SCORED_DIR, MODEL_DIR):
    d.mkdir(parents=True, exist_ok=True)

NUMERIC = ["tenure", "MonthlyCharges", "TotalCharges", "NumAddOnServices"]
CATEGORICAL = ["gender", "SeniorCitizen", "Partner", "Dependents", "PhoneService", "MultipleLines",
               "InternetService", "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
               "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod"]
FEATURES = NUMERIC + CATEGORICAL
# Risk tiers on the calibrated probability. Anchored to meaning, not tuned on results:
#   Low    < 0.25  : below the 26.5% company base rate
#   Medium 0.25-0.50 : around/above base rate but less likely than not to churn
#   High   >= 0.50 : at least as likely to churn as not
LOW_T, HIGH_T = 0.25, 0.50
CV = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)


def load_xy():
    df = pd.read_csv(CLEAN_PATH)
    return df, df[FEATURES], df["ChurnFlag"]


def make_preprocessor(scale=True):
    num = StandardScaler() if scale else "passthrough"
    return ColumnTransformer([("num", num, NUMERIC),
                              ("cat", OneHotEncoder(handle_unknown="ignore", drop="if_binary"), CATEGORICAL)])


def model_specs():
    """name -> (pipeline, param_grid)."""
    return {
        "Logistic Regression": (
            Pipeline([("prep", make_preprocessor(True)),
                      ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=RANDOM_STATE))]),
            {"clf__C": [0.01, 0.1, 1, 10, 100]}),
        "Decision Tree": (
            Pipeline([("prep", make_preprocessor(False)),
                      ("clf", DecisionTreeClassifier(class_weight="balanced", random_state=RANDOM_STATE))]),
            {"clf__max_depth": [3, 4, 5, 6, 8], "clf__min_samples_leaf": [20, 50, 100]}),
        "Random Forest": (
            Pipeline([("prep", make_preprocessor(False)),
                      ("clf", RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                                                     n_jobs=-1, random_state=RANDOM_STATE))]),
            {"clf__max_depth": [6, 10, None], "clf__min_samples_leaf": [5, 10, 20], "clf__max_features": ["sqrt"]}),
    }


def evaluate(y_true, proba, thr=0.5):
    pred = (proba >= thr).astype(int)
    return {"accuracy": accuracy_score(y_true, pred), "precision": precision_score(y_true, pred),
            "recall": recall_score(y_true, pred), "f1": f1_score(y_true, pred),
            "roc_auc": roc_auc_score(y_true, proba), "pr_auc": average_precision_score(y_true, proba)}


def tier(p):
    return np.where(p >= HIGH_T, "High", np.where(p >= LOW_T, "Medium", "Low"))


def run():
    df, X, y = load_xy()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE)
    split_info = {"train_rows": len(X_tr), "test_rows": len(X_te), "train_churn_rate": round(y_tr.mean() * 100, 2),
                  "test_churn_rate": round(y_te.mean() * 100, 2)}
    print("Split:", split_info)
    print("Majority-class baseline accuracy (test):", round(1 - y_te.mean(), 4), "| recall 0 | F1 0")

    # ---- tune + evaluate ------------------------------------------------------------------
    fitted, rows, test_proba, best_params = {}, [], {}, {}
    for name, (pipe, grid) in model_specs().items():
        gs = GridSearchCV(pipe, grid, scoring="roc_auc", cv=CV, n_jobs=-1, refit=True).fit(X_tr, y_tr)
        p = gs.predict_proba(X_te)[:, 1]
        m = evaluate(y_te, p)
        m.update({"model": name, "cv_roc_auc_train": gs.best_score_})
        rows.append(m); fitted[name] = gs.best_estimator_; test_proba[name] = p
        best_params[name] = {k.replace("clf__", ""): v for k, v in gs.best_params_.items()}
        print(f"{name}: best={best_params[name]} cvAUC={gs.best_score_:.4f} test={ {k: round(v, 4) for k, v in m.items() if k != 'model'} }")
    comp = pd.DataFrame(rows).set_index("model")[["cv_roc_auc_train", "accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"]].round(4)
    comp.to_csv(TABLE_DIR / "model_comparison.csv")
    print("\n", comp)

    # model choice: highest cross-validated ROC-AUC on TRAINING data (test set not used to choose)
    best_name = comp.cv_roc_auc_train.idxmax()
    best_pipe = fitted[best_name]
    print("\nSelected model (by training-CV ROC-AUC):", best_name)

    # ---- confusion matrices ---------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    cms = {}
    for ax, (name, p) in zip(axes, test_proba.items()):
        cm = confusion_matrix(y_te, (p >= .5).astype(int)); cms[name] = cm.tolist()
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax,
                    xticklabels=["Pred retained", "Pred churn"], yticklabels=["Actual retained", "Actual churn"])
        ax.set_title(f"{name}\n(threshold 0.50, test set)")
    fig.tight_layout(); fig.savefig(FIG_DIR / "12_confusion_matrices.png", bbox_inches="tight"); plt.close(fig)

    # ---- ROC and precision-recall curves --------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for name, p in test_proba.items():
        fpr, tpr, _ = roc_curve(y_te, p); axes[0].plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(y_te, p):.3f})")
        pr, rc, _ = precision_recall_curve(y_te, p); axes[1].plot(rc, pr, label=f"{name} (AP {average_precision_score(y_te, p):.3f})")
    axes[0].plot([0, 1], [0, 1], "k--", lw=1, label="Chance"); axes[0].set_title("ROC Curves (test set)")
    axes[0].set_xlabel("False positive rate"); axes[0].set_ylabel("True positive rate"); axes[0].legend(loc="lower right")
    axes[1].axhline(y_te.mean(), color="k", ls="--", lw=1, label=f"Base rate {y_te.mean():.2f}")
    axes[1].set_title("Precision-Recall Curves (test set)"); axes[1].set_xlabel("Recall"); axes[1].set_ylabel("Precision"); axes[1].legend()
    fig.tight_layout(); fig.savefig(FIG_DIR / "13_roc_pr_curves.png", bbox_inches="tight"); plt.close(fig)

    # ---- feature importance ---------------------------------------------------------------
    perm = permutation_importance(best_pipe, X_te, y_te, scoring="roc_auc", n_repeats=15, random_state=RANDOM_STATE, n_jobs=-1)
    pi = pd.DataFrame({"feature": FEATURES, "auc_drop": perm.importances_mean, "std": perm.importances_std}).sort_values("auc_drop", ascending=False)
    pi.to_csv(TABLE_DIR / "feature_importance_permutation.csv", index=False)

    lr = fitted["Logistic Regression"]
    names = lr.named_steps["prep"].get_feature_names_out()
    coef = pd.DataFrame({"feature": [n.split("__", 1)[1] for n in names], "coef": lr.named_steps["clf"].coef_[0]})
    coef["odds_ratio"] = np.exp(coef.coef)
    coef = coef.reindex(coef.coef.abs().sort_values(ascending=False).index)
    coef.to_csv(TABLE_DIR / "logistic_coefficients.csv", index=False)

    rf = fitted["Random Forest"]
    rf_names = [n.split("__", 1)[1] for n in rf.named_steps["prep"].get_feature_names_out()]
    rfi = pd.DataFrame({"feature": rf_names, "importance": rf.named_steps["clf"].feature_importances_}).sort_values("importance", ascending=False)
    rfi.to_csv(TABLE_DIR / "feature_importance_random_forest.csv", index=False)

    fig, axes = plt.subplots(1, 3, figsize=(20, 7))
    top = pi.head(12)[::-1]
    axes[0].barh(top.feature, top.auc_drop, xerr=top["std"], color=C_CHURNED)
    axes[0].set_title(f"Permutation Importance ({best_name})\n(drop in test ROC-AUC when shuffled)"); axes[0].set_xlabel("Mean AUC drop")
    t2 = rfi.head(12)[::-1]; axes[1].barh(t2.feature, t2.importance, color=C_RETAINED)
    axes[1].set_title("Random Forest Impurity Importance\n(one-hot level)"); axes[1].set_xlabel("Importance")
    c2 = pd.concat([coef.head(8), coef.tail(0)]).sort_values("coef")
    cpos = coef.sort_values("coef").head(6); cneg = coef.sort_values("coef").tail(6)
    cc = pd.concat([cpos, cneg]).sort_values("coef")
    axes[2].barh(cc.feature, cc.coef, color=[C_RETAINED if v < 0 else C_CHURNED for v in cc.coef])
    axes[2].set_title("Logistic Regression Coefficients\n(standardised; red = raises churn odds)"); axes[2].set_xlabel("Coefficient (log-odds)")
    fig.tight_layout(); fig.savefig(FIG_DIR / "14_feature_importance.png", bbox_inches="tight"); plt.close(fig)

    # decision tree rules (explainability)
    dt = fitted["Decision Tree"]; dt_names = [n.split("__", 1)[1] for n in dt.named_steps["prep"].get_feature_names_out()]
    shallow = DecisionTreeClassifier(max_depth=3, min_samples_leaf=50, class_weight="balanced", random_state=RANDOM_STATE)
    shallow.fit(dt.named_steps["prep"].transform(X_tr), y_tr)
    rules = export_text(shallow, feature_names=dt_names)
    (TABLE_DIR / "decision_tree_rules_depth3.txt").write_text(rules)
    fig, ax = plt.subplots(figsize=(22, 9))
    plot_tree(shallow, feature_names=dt_names, class_names=["Retained", "Churn"], filled=True, rounded=True, fontsize=9, ax=ax, impurity=False)
    ax.set_title("Explainable Decision Tree (depth 3, for interpretation)")
    fig.savefig(FIG_DIR / "15_decision_tree_depth3.png", bbox_inches="tight"); plt.close(fig)

    # ---- calibrated, out-of-fold risk scores for EVERY customer ---------------------------
    scoring_model = CalibratedClassifierCV(clone(best_pipe), method="sigmoid", cv=5)
    oof = cross_val_predict(scoring_model, X, y, cv=CV, method="predict_proba", n_jobs=-1)[:, 1]
    oof_auc = roc_auc_score(y, oof)

    # held-out check: calibrated model trained on train split only, scored on test
    cal_tr = CalibratedClassifierCV(clone(best_pipe), method="sigmoid", cv=5).fit(X_tr, y_tr)
    p_te_cal = cal_tr.predict_proba(X_te)[:, 1]
    test_tiers = pd.DataFrame({"tier": tier(p_te_cal), "churn": y_te.values})
    tier_test = test_tiers.groupby("tier").churn.agg(customers="count", churned="sum", observed_churn_rate=lambda s: s.mean()).reindex(["Low", "Medium", "High"])

    out = df[["customerID", "Contract", "tenure", "TenureGroup", "MonthlyCharges", "TotalCharges", "PaymentMethod",
              "InternetService", "TechSupport", "OnlineSecurity", "SeniorCitizen", "Dependents", "Partner",
              "PaperlessBilling", "NumAddOnServices", "Churn", "ChurnFlag"]].copy()
    out["churn_probability"] = oof.round(4)
    out["risk_tier"] = tier(oof)
    out["revenue_at_risk"] = (out.churn_probability * out.MonthlyCharges).round(2)  # expected monthly revenue loss
    out.to_csv(SCORED_DIR / "customer_risk_scores.csv", index=False)

    tier_all = out.groupby("risk_tier").agg(customers=("customerID", "count"), churned=("ChurnFlag", "sum"),
        observed_churn_rate=("ChurnFlag", "mean"), avg_predicted_prob=("churn_probability", "mean"),
        avg_monthly_charge=("MonthlyCharges", "mean"), monthly_revenue=("MonthlyCharges", "sum")).reindex(["Low", "Medium", "High"])
    tier_all.round(4).to_csv(TABLE_DIR / "risk_tier_summary_oof.csv"); tier_test.round(4).to_csv(TABLE_DIR / "risk_tier_summary_test.csv")
    print("\nRisk tiers (out-of-fold, all customers):\n", tier_all.round(3))
    print("\nRisk tiers (held-out test set):\n", tier_test.round(3))

    # tier + calibration figure
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    cnt = tier_all.customers
    axes[0].bar(cnt.index, cnt.values, color=["#4CAF50", "#F2B134", C_CHURNED])
    for i, (c, r) in enumerate(zip(cnt.values, tier_all.observed_churn_rate)):
        axes[0].text(i, c + 40, f"{c:,}\n(churned: {r*100:.1f}%)", ha="center", fontsize=9)
    axes[0].set_title("Customers by Risk Tier"); axes[0].set_ylabel("Customers"); axes[0].set_ylim(0, cnt.max() * 1.2)
    axes[1].hist(oof[y == 0], bins=40, alpha=.65, color=C_RETAINED, label="Retained"); axes[1].hist(oof[y == 1], bins=40, alpha=.65, color=C_CHURNED, label="Churned")
    for t in (LOW_T, HIGH_T): axes[1].axvline(t, color="k", ls="--", lw=1)
    axes[1].set_title("Out-of-fold Churn Probability (dashed = tier cut-offs)"); axes[1].set_xlabel("Predicted churn probability"); axes[1].legend()
    fr, mp = calibration_curve(y, oof, n_bins=10, strategy="quantile")
    axes[2].plot(mp, fr, marker="o", color=C_CHURNED, label="Calibrated model"); axes[2].plot([0, 1], [0, 1], "k--", label="Perfect calibration")
    axes[2].set_title("Calibration (out-of-fold)"); axes[2].set_xlabel("Mean predicted probability"); axes[2].set_ylabel("Observed churn rate"); axes[2].legend()
    fig.tight_layout(); fig.savefig(FIG_DIR / "16_risk_tiers.png", bbox_inches="tight"); plt.close(fig)

    # ---- final model (all data) for scoring new customers ---------------------------------
    final = CalibratedClassifierCV(clone(best_pipe), method="sigmoid", cv=5).fit(X, y)
    joblib.dump({"model": final, "features": FEATURES, "low_threshold": LOW_T, "high_threshold": HIGH_T,
                 "model_name": best_name, "best_params": best_params[best_name]}, MODEL_DIR / "churn_model.joblib")

    # ---- summary json for reports ---------------------------------------------------------
    best_row = comp.loc[best_name]
    summary = {"split": split_info, "baseline_accuracy_test": round(1 - float(y_te.mean()), 4), "selected_model": best_name,
               "best_params": {k: (None if v is None else (int(v) if isinstance(v, (np.integer,)) else v)) for k, v in best_params[best_name].items()},
               "comparison": comp.reset_index().to_dict("records"), "confusion_matrices": cms,
               "oof_auc_calibrated": round(float(oof_auc), 4),
               "tier_oof": tier_all.reset_index().round(4).to_dict("records"), "tier_test": tier_test.reset_index().round(4).to_dict("records"),
               "thresholds": {"low": LOW_T, "high": HIGH_T},
               "permutation_top": pi.head(10).round(4).to_dict("records"),
               "lr_top_coef": coef.head(10).round(3).to_dict("records"),
               "revenue_at_risk_total": round(float(out.revenue_at_risk.sum()), 2),
               "revenue_at_risk_high": round(float(out.loc[out.risk_tier == "High", "revenue_at_risk"].sum()), 2),
               "monthly_revenue_total": round(float(out.MonthlyCharges.sum()), 2)}
    (TABLE_DIR / "model_summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print("\nTop permutation importance:\n", pi.head(8).round(4).to_string(index=False))
    print("\nTop LR coefficients:\n", coef.head(10).round(3).to_string(index=False))
    print("\nTree rules (depth 3):\n", rules)
    print("OOF calibrated AUC:", round(oof_auc, 4))
    return summary


if __name__ == "__main__":
    run()
