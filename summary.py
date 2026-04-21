def build_summary(today_data, yesterday_data, top_n):
      vendors_today = sorted(
          today_data.get("vendors", []),
          key=lambda item: float(item.get("total_collect_h", 0) or 0),
          reverse=True,
      )

      top_vendors = []
      for vendor in vendors_today[:top_n]:
          top_vendors.append({
              "vendor": vendor.get("vendor", ""),
              "people": int(vendor.get("count", 0) or 0),
              "collect_h": round(float(vendor.get("total_collect_h", 0) or 0), 2),
              "qc_h": round(float(vendor.get("total_qc_h", 0) or 0), 2),
              "qc_rate": round(float(vendor.get("qc_rate", 0) or 0), 1),
          })

      summary = {
          "date": today_data.get("date"),
          "total_persons": int(today_data.get("total_persons", 0) or 0),
          "senior_persons": int(today_data.get("senior_persons", 0) or 0),
          "junior_persons": int(today_data.get("junior_persons", 0) or 0),
          "total_vendors": int(today_data.get("total_vendors", 0) or 0),
          "total_collect_h": round(float(today_data.get("total_collect_h", 0) or 0), 2),
          "total_qc_h": round(float(today_data.get("total_qc_h", 0) or 0), 2),
          "overall_qc_rate": round(float(today_data.get("overall_qc_rate", 0) or 0), 1),
          "top_vendors": top_vendors,
      }

      if yesterday_data:
          yesterday_total_collect_h = round(float(yesterday_data.get("total_collect_h", 0) or 0), 2)
          yesterday_total_persons = int(yesterday_data.get("total_persons", 0) or 0)

          summary["yesterday_total_collect_h"] = yesterday_total_collect_h
          summary["yesterday_total_persons"] = yesterday_total_persons
          summary["delta_collect_h_vs_yesterday"] = round(
              summary["total_collect_h"] - yesterday_total_collect_h, 2
          )
          summary["delta_persons_vs_yesterday"] = (
              summary["total_persons"] - yesterday_total_persons
          )

      return summary