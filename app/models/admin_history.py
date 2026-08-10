"""app/models/admin_history.py — Admin action audit trail."""
from app.models.base_model import BaseModel


class AdminHistoryModel(BaseModel):
    TABLE = 'admin_history'

    @classmethod
    def create(cls, admin_id, action, details, target_user_id=None,
               target_user_name=None, admin_name=''):
        return cls.execute(
            'INSERT INTO admin_history(admin_id, admin_name, action, details, '
            'target_user_id, target_user_name, created_at) VALUES(%s,%s,%s,%s,%s,%s,NOW())',
            (admin_id, admin_name, action, details,
             target_user_id, target_user_name)
        )

    @classmethod
    def recent(cls, query='', action='', limit=10):
        sql = 'SELECT * FROM admin_history'
        params = []
        where_clauses = []
        if action:
            where_clauses.append('action = %s')
            params.append(action)
        if query:
            search = f'%{query}%'
            where_clauses.append(
                '(details LIKE %s OR admin_name LIKE %s OR target_user_name LIKE %s)')
            params.extend([search, search, search])
        if where_clauses:
            sql += ' WHERE ' + ' AND '.join(where_clauses)
        sql += ' ORDER BY created_at DESC LIMIT %s'
        params.append(limit)
        return cls.fetch_all(sql, tuple(params)) or []
