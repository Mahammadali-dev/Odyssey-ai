from typing import List, Dict, Any

class TimelineBuilder:
    def build(self, parsed_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        # 1. Sort results by document_date (None dates go to end)
        def sort_key(x):
            return x.get("document_date") or "9999-99-99"
            
        sorted_results = sorted(parsed_results, key=sort_key)
        
        # 2. Build timeline
        timeline = []
        for result in sorted_results:
            timeline.append({
                "date": result.get("document_date"),
                "document_type": result.get("document_type"),
                "findings": result.get("findings", {}),
                "source_filename": result.get("source_filename")
            })
            
        # 3. Build longitudinal_trends
        marker_history = {}
        for item in timeline:
            date = item["date"]
            if not date:
                continue
                
            findings = item["findings"]
            for marker, data in findings.items():
                if isinstance(data, dict) and "value" in data:
                    try:
                        val = float(data["value"])
                        if marker not in marker_history:
                            marker_history[marker] = []
                        marker_history[marker].append({"date": date, "value": val})
                    except ValueError:
                        pass
        
        longitudinal_trends = {m: sorted(history, key=lambda x: x["date"]) 
                               for m, history in marker_history.items() if len(history) >= 2}
                               
        # 4. Build trend_analysis
        trend_analysis = {}
        for marker, history in longitudinal_trends.items():
            if len(history) >= 3:
                first_val = history[0]["value"]
                last_val = history[-1]["value"]
                
                if first_val == 0:
                    change_percent = 0
                else:
                    change_percent = ((last_val - first_val) / first_val) * 100
                    
                if abs(change_percent) < 10:
                    direction = "stable"
                elif change_percent > 0:
                    direction = "rising"
                else:
                    direction = "falling"
                    
                rate_of_change = None # Simplified for now, needs date parsing to compute per year
                
                marker_lower = marker.lower()
                significance = f"trending {direction}"
                if direction == "rising" and marker_lower in ["ferritin", "iron"]:
                    significance = "progressive accumulation pattern"
                elif direction == "falling" and marker_lower == "ceruloplasmin":
                    significance = "progressive copper metabolism dysfunction"
                elif direction == "rising" and marker_lower in ["alt", "ast"]:
                    significance = "progressive liver damage"
                elif direction == "falling" and marker_lower == "hemoglobin":
                    significance = "progressive anemia"
                elif direction == "rising" and marker_lower == "bilirubin":
                    significance = "progressive liver dysfunction"
                
                trend_analysis[marker] = {
                    "direction": direction,
                    "change_percent": change_percent,
                    "rate_of_change": rate_of_change,
                    "significance": significance
                }
                
        return {
            "timeline": timeline,
            "longitudinal_trends": longitudinal_trends,
            "trend_analysis": trend_analysis
        }
