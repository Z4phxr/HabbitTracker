"""
Sleep tracking service layer.

This module extracts sleep calculation logic from views into a dedicated
service layer. It provides a clean API for computing sleep summaries for
day/week/month periods without coupling to request/response objects.

Performance optimizations:
- Batch fetching: get_range_summary() fetches all sleep logs in a single query
  instead of one query per day, reducing database load significantly.
"""

from datetime import date, time, timedelta, datetime
from typing import List, Optional, Tuple, Dict
from dataclasses import dataclass
from collections import defaultdict
from django.contrib.auth.models import User
from django.utils.timezone import make_aware
from base.models import SleepLog


@dataclass
class DaySleepSummary:
    """Summary of sleep data for a single day (24-hour period)."""
    sleep_time_str: str
    total_sleep: timedelta
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    bar_left: float = 0.0  # Percentage (0-100) for bar position
    bar_width: float = 0.0  # Percentage (0-100) for bar width
    
    @property
    def sleep_hours(self) -> float:
        """Get sleep duration in decimal hours (e.g., 7.5 for 7h 30min)."""
        return self.total_sleep.total_seconds() / 3600


@dataclass
class RangeSleepSummary:
    """Summary of sleep data for a date range (week/month)."""
    days: List[date]
    daily_summaries: List[DaySleepSummary]
    average_sleep: timedelta


class SleepService:
    """
    Service for calculating sleep statistics.
    
    This service extracts sleep calculation logic from views and provides
    a clean, testable API. All calculations use the "night period" concept:
    - Night period: 18:00 on date D to 18:00 on date D+1
    - Labeled by wake-up date (D+1)
 
    """
    
    NIGHT_START_HOUR = 18
    HOURS_IN_PERIOD = 24
    
    def _fetch_logs_for_range(self, user: User, days: List[date]) -> Dict[date, Optional[SleepLog]]:
        """
        Batch fetch all sleep logs for a date range in a single query.
        
        This is a performance optimization that replaces N individual queries
        (one per day) with a single query that fetches all relevant logs.
        
        Args:
            user: User to get sleep data for
            days: List of wake-up dates to fetch logs for
        
        Returns:
            Dict mapping each day to its most recent sleep log (or None)
        
        Performance:
            - Old approach: N queries (1 per day)
            - New approach: 1 query for all days
            - Week view: 7 queries → 1 query (85% reduction)
            - Month view: 30 queries → 1 query (97% reduction)
        """
        if not days:
            return {}
        
        # Calculate the date range for all night periods
        # For days [D1, D2, ..., DN], we need logs from:
        # (D1-1) 18:00 to DN 18:00
        first_day = min(days)
        last_day = max(days)
        
        # Start: 18:00 on the day before first_day
        range_start = make_aware(
            datetime.combine(first_day - timedelta(days=1), time(self.NIGHT_START_HOUR, 0))
        )
        
        # End: 18:00 on last_day
        range_end = make_aware(
            datetime.combine(last_day, time(self.NIGHT_START_HOUR, 0))
        )
        
        # Fetch all logs that overlap with the entire date range
        all_logs = SleepLog.objects.filter(
            user=user,
            start__lt=range_end,
            end__gt=range_start
        ).order_by('-end')
        
        # Group logs by the day they belong to
        # A log belongs to day D if it overlaps with night period (D-1 18:00, D 18:00)
        day_to_log: Dict[date, Optional[SleepLog]] = {day: None for day in days}
        
        for log in all_logs:
            # Check which day(s) this log overlaps with
            for day in days:
                night_date = day - timedelta(days=1)
                night_start = make_aware(
                    datetime.combine(night_date, time(self.NIGHT_START_HOUR, 0))
                )
                night_end = night_start + timedelta(hours=self.HOURS_IN_PERIOD)
                
                # Check if log overlaps with this night period
                if log.start < night_end and log.end > night_start:
                    # Use the most recent log for this day (logs are ordered by -end)
                    if day_to_log[day] is None:
                        day_to_log[day] = log
        
        return day_to_log
    
    def _calculate_day_summary(
        self, 
        day: date, 
        log: Optional[SleepLog]
    ) -> DaySleepSummary:
        """
        Calculate sleep summary for a single day given a pre-fetched log.
        
        This is an internal helper that processes a log without making
        additional database queries.
        
        Args:
            day: Wake-up date
            log: Pre-fetched sleep log (or None if no sleep)
        
        Returns:
            DaySleepSummary: Complete sleep data
        """
        night_date = day - timedelta(days=1)
        night_start = make_aware(
            datetime.combine(night_date, time(self.NIGHT_START_HOUR, 0))
        )
        night_end = night_start + timedelta(hours=self.HOURS_IN_PERIOD)
        
        # Calculate total sleep duration
        total_sleep = timedelta(0)
        start_time = None
        end_time = None
        
        if log:
            overlap_start = max(log.start, night_start)
            overlap_end = min(log.end, night_end)
            total_sleep = max(overlap_end - overlap_start, timedelta(0))
            start_time = overlap_start
            end_time = overlap_end
        
        # Format sleep duration
        hours = total_sleep.seconds // 3600
        minutes = (total_sleep.seconds % 3600) // 60
        sleep_time_str = f"{hours}h {minutes}min" if total_sleep else "–"
        
        # Calculate bar position and width for visualization
        bar_left = 0.0
        bar_width = 0.0
        
        if log and start_time and end_time:
            # Calculate position: minutes from night_start / total minutes in period * 100
            minutes_from_start = (start_time - night_start).total_seconds() / 60
            bar_left = (minutes_from_start / (self.HOURS_IN_PERIOD * 60)) * 100
            
            # Calculate width: duration / total minutes in period * 100
            sleep_minutes = (end_time - start_time).total_seconds() / 60
            bar_width = (sleep_minutes / (self.HOURS_IN_PERIOD * 60)) * 100
        
        return DaySleepSummary(
            sleep_time_str=sleep_time_str,
            total_sleep=total_sleep,
            start=start_time,
            end=end_time,
            bar_left=bar_left,
            bar_width=bar_width
        )
    
    def get_day_summary(self, user: User, day: date) -> DaySleepSummary:
        """
        Calculate sleep summary for a single day.
        
        The "day" parameter represents the wake-up date. The calculation
        analyzes the night period from 18:00 on (day - 1) to 18:00 on day.
        
        Args:
            user: User to get sleep data for
            day: Wake-up date (the day user wakes up)
        
        Returns:
            DaySleepSummary: Complete sleep data including total sleep duration
        
        """

        night_date = day - timedelta(days=1)
        night_start = make_aware(datetime.combine(night_date, time(self.NIGHT_START_HOUR, 0)))
        night_end = night_start + timedelta(hours=self.HOURS_IN_PERIOD)
        
        # Find sleep logs overlapping with this night period
        logs = SleepLog.objects.filter(
            user=user,
            start__lt=night_end,
            end__gt=night_start
        ).order_by('-end')
        
        # Use only the newest log (most recent sleep session)
        log = logs.first()
        
        # Calculate total sleep duration
        total_sleep = timedelta(0)
        if log:
            overlap_start = max(log.start, night_start)
            overlap_end = min(log.end, night_end)
            total_sleep = max(overlap_end - overlap_start, timedelta(0))
        
        # Format sleep duration
        hours = total_sleep.seconds // 3600
        minutes = (total_sleep.seconds % 3600) // 60
        sleep_time_str = f"{hours}h {minutes}min" if total_sleep else "–"
        
        # Calculate bar position and width for visualization (18:00-18:00 period)
        bar_left = 0.0
        bar_width = 0.0
        start_time = None
        end_time = None
        
        if log:
            # Clamp to night period
            start_time = max(log.start, night_start)
            end_time = min(log.end, night_end)
            
            # Calculate position: minutes from night_start / total minutes in period * 100
            minutes_from_start = (start_time - night_start).total_seconds() / 60
            bar_left = (minutes_from_start / (self.HOURS_IN_PERIOD * 60)) * 100
            
            # Calculate width: duration / total minutes in period * 100
            sleep_minutes = (end_time - start_time).total_seconds() / 60
            bar_width = (sleep_minutes / (self.HOURS_IN_PERIOD * 60)) * 100
        
        return DaySleepSummary(
            sleep_time_str=sleep_time_str,
            total_sleep=total_sleep,
            start=start_time,
            end=end_time,
            bar_left=bar_left,
            bar_width=bar_width
        )
    
    def get_range_summary(
        self,
        user: User,
        days: List[date]
    ) -> RangeSleepSummary:
        """
        Calculate sleep summary for a range of days (week/month).
        
        This method uses batch fetching to get all sleep logs in a single
        database query, then processes them in memory. This is significantly
        more efficient than the old approach of querying once per day.
        
        Args:
            user: User to get sleep data for
            days: List of wake-up dates to analyze
        
        Returns:
            RangeSleepSummary: Summaries for each day plus aggregate stats
        
        Performance:
            - Week (7 days): ~7 queries → 1 query
            - Month (30 days): ~30 queries → 1 query
        """
        # Batch fetch all logs in a single query
        day_to_log = self._fetch_logs_for_range(user, days)
        
        # Calculate summaries using pre-fetched logs (no additional queries)
        daily_summaries = [
            self._calculate_day_summary(day, day_to_log.get(day))
            for day in days
        ]
        
        # Calculate average sleep (exclude days with no sleep data)
        sleep_durations = [s.total_sleep for s in daily_summaries if s.total_sleep]
        if sleep_durations:
            total_seconds = sum(d.total_seconds() for d in sleep_durations)
            avg_seconds = total_seconds / len(sleep_durations)
            average_sleep = timedelta(seconds=avg_seconds)
        else:
            average_sleep = timedelta(0)
        
        return RangeSleepSummary(
            days=days,
            daily_summaries=daily_summaries,
            average_sleep=average_sleep
        )
    
    def get_week_summary(self, user: User, week_start: date) -> RangeSleepSummary:
        """
        Calculate sleep summary for a week starting from Monday.
        
        Args:
            user: User to get sleep data for
            week_start: Monday of the week (will be adjusted if not Monday)
        
        Returns:
            RangeSleepSummary: Sleep data for 7 days
        """
        # Ensure week_start is Monday
        monday = week_start - timedelta(days=week_start.weekday())
        week_days = [monday + timedelta(days=i) for i in range(7)]
        return self.get_range_summary(user, week_days)
    
    def get_month_summary(self, user: User, year: int, month: int) -> RangeSleepSummary:
        """
        Calculate sleep summary for an entire month.
        
        Args:
            user: User to get sleep data for
            year: Year (e.g., 2026)
            month: Month (1-12)
        
        Returns:
            RangeSleepSummary: Sleep data for all days in month
        """
        import calendar
        num_days = calendar.monthrange(year, month)[1]
        month_days = [date(year, month, day) for day in range(1, num_days + 1)]
        return self.get_range_summary(user, month_days)
