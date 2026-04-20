import { Component, OnInit } from '@angular/core'; 
import { DashboardService } from 'src/app/core/services/dashboard.service';

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.component.html',
  styleUrls: ['./dashboard.component.scss']
})
export class DashboardComponent implements OnInit {

  counts: any = {};

  stations: any[] = [
    {
      id: 'cam10',
      name: '10 – BOBBIN STOPPER PRESSING',
      percent: '0%',
      status: '0',
      img: ''
    },
    {
      id: 'cam9',
      name: 'MIDDLE TESTING',
      percent: '0%',
      status: '0',
      img: ''
    }
  ];

  constructor(private service: DashboardService) {}

  ngOnInit() {
    this.loadData();

    setInterval(() => {
      this.loadData();
    }, 2000);
  }

  loadData() {
    this.service.getCounts().subscribe((res: any) => {

      this.counts = res;

      this.stations.forEach(st => {

        // 🎥 Live Video URL
        st.img = this.service.getVideo(st.id);

        // 📊 Count
        let count = this.counts[st.id] || 0;

        // 🎯 Target (you can change later from DB)
        let target = 100;

        let efficiency = (count / target) * 100;

        st.percent = efficiency.toFixed(1) + '%';

        // 🎨 Status color
        if (efficiency >= 80) {
          st.status = '0'; // green
        } else if (efficiency >= 70) {
          st.status = '1'; // yellow
        } else {
          st.status = '2'; // red
        }
      });

    });
  }
}