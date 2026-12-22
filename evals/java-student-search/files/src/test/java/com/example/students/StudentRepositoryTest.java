package com.example.students;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class StudentRepositoryTest {
    private StudentRepository repository;

    @BeforeEach
    void createDatabase() throws SQLException {
        JdbcDataSource dataSource = new JdbcDataSource();
        dataSource.setURL("jdbc:h2:mem:" + UUID.randomUUID() + ";DB_CLOSE_DELAY=-1");
        try (Connection connection = dataSource.getConnection(); Statement statement = connection.createStatement()) {
            statement.execute("CREATE TABLE student (id BIGINT PRIMARY KEY, name VARCHAR(100) NOT NULL,"
                    + " email VARCHAR(200) NOT NULL, enrolled_on DATE NOT NULL)");
            statement.execute("INSERT INTO student VALUES (1, 'Ama Mensah', 'ama@example.com', '2026-01-10')");
        }
        repository = new StudentRepository(dataSource);
    }

    @Test
    void findsStudentById() {
        assertEquals("Ama Mensah", repository.findById(1).orElseThrow().name());
    }

    @Test
    void returnsEmptyWhenStudentDoesNotExist() {
        assertTrue(repository.findById(99).isEmpty());
    }
}
