import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';

@Injectable({
  providedIn: 'root'
})
export class DashboardService {

  baseUrl = 'http://localhost:5000';

  constructor(private http: HttpClient) {}

  getCounts() {
    return this.http.get<any>(`${this.baseUrl}/counts`);
  }

  getVideo(camId: string) {
    return `${this.baseUrl}/video/${camId}`;
  }
}