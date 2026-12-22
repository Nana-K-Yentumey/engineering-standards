package com.example.students;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.logging.Logger;
import javax.sql.DataSource;

public class StudentRepository {
    private static final Logger LOGGER = Logger.getLogger(StudentRepository.class.getName());
    private static final String FIND_BY_ID = "SELECT id, name, email, enrolled_on FROM student WHERE id = ?";

    private final DataSource dataSource;

    public StudentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Student> findById(long id) {
        try (Connection connection = dataSource.getConnection();
                PreparedStatement statement = connection.prepareStatement(FIND_BY_ID)) {
            statement.setLong(1, id);
            try (ResultSet results = statement.executeQuery()) {
                Optional<Student> student = results.next() ? Optional.of(toStudent(results)) : Optional.empty();
                LOGGER.fine(() -> "Looked up student " + id);
                return student;
            }
        } catch (SQLException e) {
            throw new RepositoryException("Could not load student " + id, e);
        }
    }

    private static Student toStudent(ResultSet results) throws SQLException {
        return new Student(
                results.getLong("id"),
                results.getString("name"),
                results.getString("email"),
                results.getDate("enrolled_on").toLocalDate());
    }
}
