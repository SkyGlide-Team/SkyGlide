"""Run with: python -m track_d.demo_contract"""
import json

from track_d.intent_bridge import TaskSlots


def main():
    slots = TaskSlots("session_demo", "task_demo", "bookmarks.create_folder")
    cases = [
        ("أنشئ مجلدًا في المفضلة باسم دراستي_4250", "new", {"folder_name": "دراستي_4250"}),
        ("لا، سمّه مصادري_4250", "modify", {"folder_name": "مصادري_4250"}),
        ("خلاص وقف، لا تحفظ شيء", "cancel", {}),
    ]
    for instruction, update_type, values in cases:
        message = slots.update(update_type=update_type, parameters=values)
        print("أمر المستخدم:", instruction)
        print("فهم تجريبي مُدخل يدويًا:", json.dumps({"update_type": update_type, "skill_id": slots.skill_id, "parameters": values}, ensure_ascii=False))
        print("رسالة C:", json.dumps(message, ensure_ascii=False))
        print()
    print("PASS | contract fixture only | no model or desktop action")


if __name__ == "__main__":
    main()
