package com.example.students;

import java.time.LocalDate;

public record Student(long id, String name, String email, LocalDate enrolledOn) {}
