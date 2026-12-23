# views/statistics_view.py
from flask import session, jsonify, send_file
from models.training_record import TrainingRecordModel
from models.user import UserModel
from utils.reports import ReportGenerator


class StatisticsView:
    def __init__(self):
        self.record_model = TrainingRecordModel()
        self.user_model = UserModel()

    def get_overview(self):
        """获取总体统计"""
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'error': '未登录'})

        stats = self.record_model.get_statistics(user_id)
        records = self.record_model.get_user_records(user_id, 10)

        total_sessions = sum(s['total_count'] for s in stats)
        total_duration = sum(s['total_duration'] for s in stats)
        avg_score = sum(s['avg_score'] * s['total_count'] for s in stats) / total_sessions if total_sessions > 0 else 0

        return jsonify({
            'success': True,
            'total_sessions': total_sessions,
            'total_duration': total_duration,
            'avg_score': round(avg_score, 1),
            'by_type': stats,
            'recent_records': records
        })

    def export_report(self):
        """导出训练报告"""
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'error': '未登录'})

        user = self.user_model.get_user_by_id(user_id)
        records = self.record_model.get_user_records(user_id)
        stats = self.record_model.get_statistics(user_id)

        pdf_buffer = ReportGenerator.generate_training_report(user, records, stats)
        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name=f"training_report_{user_id}.pdf",
            mimetype='application/pdf'
        )