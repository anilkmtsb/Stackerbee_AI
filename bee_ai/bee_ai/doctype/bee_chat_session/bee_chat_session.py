# Copyright (c) 2026, anilkmt@gmail.com and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class BeeChatSession(Document):
	def on_trash(self):
		frappe.db.delete("Bee Chat Message", {"session": self.name})
